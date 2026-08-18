# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.pocket_id.plugins.modules import custom_claim


BASE_PARAMS = {
    'pocket_id_url': 'https://id.example.com',
    'pocket_id_api_key': 'test-key',
    'validate_certs': True,
    'timeout': 30,
    'target_type': 'user',
    'target': 'jsmith',
    'claims': [{'key': 'department', 'value': 'engineering'}],
}


def _make_module(params, check_mode=False):
    m = MagicMock()
    m.params = {**BASE_PARAMS, **params}
    m.check_mode = check_mode
    m._diff = False
    results = {'exit': {}, 'fail': {}}
    m.exit_json.side_effect = lambda **kw: results['exit'].update(kw)

    def _fail(**kw):
        results['fail'].update(kw)
        raise SystemExit(1)

    m.fail_json.side_effect = _fail
    return m, results


# ---------------------------------------------------------------------------
# Create / set claims on user
# ---------------------------------------------------------------------------

class TestCustomClaimUserCreate:
    @patch.object(custom_claim, 'get_client_from_module')
    @patch.object(custom_claim, 'AnsibleModule')
    def test_set_claims_on_user(self, mock_am, mock_gcm):
        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {'id': 'uid1', 'username': 'jsmith'}
        client.get_user_custom_claims.return_value = []
        client.set_user_custom_claims.return_value = [{'key': 'department', 'value': 'engineering'}]

        custom_claim.run_module()

        assert res['exit']['changed'] is True
        assert res['exit']['claims'] == [{'key': 'department', 'value': 'engineering'}]
        client.set_user_custom_claims.assert_called_once()

    @patch.object(custom_claim, 'get_client_from_module')
    @patch.object(custom_claim, 'AnsibleModule')
    def test_set_claims_on_group(self, mock_am, mock_gcm):
        mod, res = _make_module({
            'target_type': 'user_group',
            'target': 'admins',
            'claims': [{'key': 'role', 'value': 'admin'}],
        })
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = {'id': 'gid1', 'name': 'admins'}
        client.get_group_custom_claims.return_value = []
        client.set_group_custom_claims.return_value = [{'key': 'role', 'value': 'admin'}]

        custom_claim.run_module()

        assert res['exit']['changed'] is True
        client.set_group_custom_claims.assert_called_once()


# ---------------------------------------------------------------------------
# Idempotent
# ---------------------------------------------------------------------------

class TestCustomClaimIdempotent:
    @patch.object(custom_claim, 'get_client_from_module')
    @patch.object(custom_claim, 'AnsibleModule')
    def test_no_change_when_claims_match(self, mock_am, mock_gcm):
        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {'id': 'uid1', 'username': 'jsmith'}
        client.get_user_custom_claims.return_value = [
            {'key': 'department', 'value': 'engineering'},
        ]

        custom_claim.run_module()

        assert res['exit']['changed'] is False
        client.set_user_custom_claims.assert_not_called()

    @patch.object(custom_claim, 'get_client_from_module')
    @patch.object(custom_claim, 'AnsibleModule')
    def test_idempotent_different_order(self, mock_am, mock_gcm):
        """Claims in different order should still be considered equal."""
        mod, res = _make_module({
            'claims': [
                {'key': 'b', 'value': '2'},
                {'key': 'a', 'value': '1'},
            ],
        })
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {'id': 'uid1', 'username': 'jsmith'}
        client.get_user_custom_claims.return_value = [
            {'key': 'a', 'value': '1'},
            {'key': 'b', 'value': '2'},
        ]

        custom_claim.run_module()

        assert res['exit']['changed'] is False


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

class TestCustomClaimUpdate:
    @patch.object(custom_claim, 'get_client_from_module')
    @patch.object(custom_claim, 'AnsibleModule')
    def test_update_existing_claims(self, mock_am, mock_gcm):
        mod, res = _make_module({
            'claims': [{'key': 'department', 'value': 'sales'}],
        })
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {'id': 'uid1', 'username': 'jsmith'}
        client.get_user_custom_claims.return_value = [
            {'key': 'department', 'value': 'engineering'},
        ]
        client.set_user_custom_claims.return_value = [
            {'key': 'department', 'value': 'sales'},
        ]

        custom_claim.run_module()

        assert res['exit']['changed'] is True

    @patch.object(custom_claim, 'get_client_from_module')
    @patch.object(custom_claim, 'AnsibleModule')
    def test_clear_all_claims(self, mock_am, mock_gcm):
        mod, res = _make_module({'claims': []})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {'id': 'uid1', 'username': 'jsmith'}
        client.get_user_custom_claims.return_value = [
            {'key': 'department', 'value': 'engineering'},
        ]
        client.set_user_custom_claims.return_value = []

        custom_claim.run_module()

        assert res['exit']['changed'] is True
        client.set_user_custom_claims.assert_called_once_with('uid1', [])


# ---------------------------------------------------------------------------
# Check mode
# ---------------------------------------------------------------------------

class TestCustomClaimCheckMode:
    @patch.object(custom_claim, 'get_client_from_module')
    @patch.object(custom_claim, 'AnsibleModule')
    def test_check_mode_reports_change(self, mock_am, mock_gcm):
        mod, res = _make_module({}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {'id': 'uid1', 'username': 'jsmith'}
        client.get_user_custom_claims.return_value = []

        custom_claim.run_module()

        assert res['exit']['changed'] is True
        client.set_user_custom_claims.assert_not_called()
        # In check mode the desired claims are returned
        assert res['exit']['claims'] == [{'key': 'department', 'value': 'engineering'}]

    @patch.object(custom_claim, 'get_client_from_module')
    @patch.object(custom_claim, 'AnsibleModule')
    def test_check_mode_no_change(self, mock_am, mock_gcm):
        mod, res = _make_module({}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {'id': 'uid1', 'username': 'jsmith'}
        client.get_user_custom_claims.return_value = [
            {'key': 'department', 'value': 'engineering'},
        ]

        custom_claim.run_module()

        assert res['exit']['changed'] is False


# ---------------------------------------------------------------------------
# Target not found
# ---------------------------------------------------------------------------

class TestCustomClaimTargetNotFound:
    @patch.object(custom_claim, 'get_client_from_module')
    @patch.object(custom_claim, 'AnsibleModule')
    def test_user_not_found(self, mock_am, mock_gcm):
        mod, res = _make_module({'target': 'nobody'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = None

        with pytest.raises(SystemExit):
            custom_claim.run_module()

        assert 'not found' in res['fail']['msg']

    @patch.object(custom_claim, 'get_client_from_module')
    @patch.object(custom_claim, 'AnsibleModule')
    def test_group_not_found(self, mock_am, mock_gcm):
        mod, res = _make_module({
            'target_type': 'user_group',
            'target': 'nonexistent',
        })
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = None

        with pytest.raises(SystemExit):
            custom_claim.run_module()

        assert 'not found' in res['fail']['msg']


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

class TestCustomClaimErrors:
    @patch.object(custom_claim, 'get_client_from_module')
    @patch.object(custom_claim, 'AnsibleModule')
    def test_api_error_calls_fail_json(self, mock_am, mock_gcm):
        from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError

        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.side_effect = PocketIDError('network error')

        with pytest.raises(SystemExit):
            custom_claim.run_module()

        assert 'network error' in res['fail']['msg']


# ---------------------------------------------------------------------------
# Helpers unit tests
# ---------------------------------------------------------------------------

class TestNormalizeClaims:
    def test_empty(self):
        assert custom_claim.normalize_claims([]) == []
        assert custom_claim.normalize_claims(None) == []

    def test_sorts_by_key(self):
        result = custom_claim.normalize_claims([
            {'key': 'z', 'value': '1'},
            {'key': 'a', 'value': '2'},
        ])
        assert result == [
            {'key': 'a', 'value': '2'},
            {'key': 'z', 'value': '1'},
        ]

    def test_strips_extra_fields(self):
        result = custom_claim.normalize_claims([
            {'key': 'x', 'value': 'y', 'id': 'ignored'},
        ])
        assert result == [{'key': 'x', 'value': 'y'}]


class TestClaimsEqual:
    def test_equal_same_order(self):
        assert custom_claim.claims_equal(
            [{'key': 'a', 'value': '1'}],
            [{'key': 'a', 'value': '1'}],
        ) is True

    def test_equal_different_order(self):
        assert custom_claim.claims_equal(
            [{'key': 'b', 'value': '2'}, {'key': 'a', 'value': '1'}],
            [{'key': 'a', 'value': '1'}, {'key': 'b', 'value': '2'}],
        ) is True

    def test_not_equal(self):
        assert custom_claim.claims_equal(
            [{'key': 'a', 'value': '1'}],
            [{'key': 'a', 'value': '2'}],
        ) is False
