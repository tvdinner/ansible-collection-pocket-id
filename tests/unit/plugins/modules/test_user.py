# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.pocket_id.plugins.modules import user


BASE_PARAMS = {
    'pocket_id_url': 'https://id.example.com',
    'pocket_id_api_key': 'test-key',
    'validate_certs': True,
    'timeout': 30,
    'username': 'jsmith',
    'state': 'present',
    'email': 'jsmith@example.com',
    'first_name': 'John',
    'last_name': 'Smith',
    'is_admin': False,
    'disabled': False,
    'groups': None,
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


EXISTING_USER = {
    'id': 'uid1',
    'username': 'jsmith',
    'email': 'jsmith@example.com',
    'firstName': 'John',
    'lastName': 'Smith',
    'isAdmin': False,
    'disabled': False,
}


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

class TestUserCreate:
    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_create_new_user(self, mock_am, mock_gcm):
        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = None
        client.create_user.return_value = {**EXISTING_USER}

        user.run_module()

        assert res['exit']['changed'] is True
        assert res['exit']['user']['username'] == 'jsmith'
        client.create_user.assert_called_once()

    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_create_user_with_groups(self, mock_am, mock_gcm):
        mod, res = _make_module({'groups': ['devs']})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = None
        client.create_user.return_value = {**EXISTING_USER}
        # First call: sync_user_groups gets current groups (empty for new user)
        # Second call: refresh after sync
        client.get_user_by_id.side_effect = [
            {**EXISTING_USER, 'userGroups': []},
            {**EXISTING_USER, 'userGroups': [{'name': 'devs', 'id': 'gid1'}]},
        ]
        client.list_user_groups.return_value = [{'id': 'gid1', 'name': 'devs'}]

        user.run_module()

        assert res['exit']['changed'] is True
        client.set_user_groups.assert_called_once_with('uid1', ['gid1'])


# ---------------------------------------------------------------------------
# Idempotent (no change)
# ---------------------------------------------------------------------------

class TestUserIdempotent:
    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_no_change_when_user_matches(self, mock_am, mock_gcm):
        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {**EXISTING_USER}

        user.run_module()

        assert res['exit']['changed'] is False
        assert res['exit']['user']['username'] == 'jsmith'
        client.update_user.assert_not_called()


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

class TestUserUpdate:
    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_update_email(self, mock_am, mock_gcm):
        mod, res = _make_module({'email': 'new@example.com'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {**EXISTING_USER}
        client.update_user.return_value = {**EXISTING_USER, 'email': 'new@example.com'}

        user.run_module()

        assert res['exit']['changed'] is True
        client.update_user.assert_called_once()

    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_update_is_admin(self, mock_am, mock_gcm):
        mod, res = _make_module({'is_admin': True})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {**EXISTING_USER}
        client.update_user.return_value = {**EXISTING_USER, 'isAdmin': True}

        user.run_module()

        assert res['exit']['changed'] is True

    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_sync_groups_adds_and_removes(self, mock_am, mock_gcm):
        mod, res = _make_module({'groups': ['new-group']})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {**EXISTING_USER}
        client.get_user_by_id.return_value = {
            **EXISTING_USER,
            'userGroups': [{'name': 'old-group', 'id': 'gid-old'}],
        }
        client.list_user_groups.return_value = [
            {'id': 'gid-old', 'name': 'old-group'},
            {'id': 'gid-new', 'name': 'new-group'},
        ]

        user.run_module()

        assert res['exit']['changed'] is True
        client.set_user_groups.assert_called_once_with('uid1', ['gid-new'])


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

class TestUserDelete:
    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_delete_existing_user(self, mock_am, mock_gcm):
        mod, res = _make_module({'state': 'absent'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {**EXISTING_USER}

        user.run_module()

        assert res['exit']['changed'] is True
        client.delete_user.assert_called_once_with('uid1')

    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_delete_nonexistent_user_no_change(self, mock_am, mock_gcm):
        mod, res = _make_module({'state': 'absent'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = None

        user.run_module()

        assert res['exit']['changed'] is False
        client.delete_user.assert_not_called()


# ---------------------------------------------------------------------------
# Check mode
# ---------------------------------------------------------------------------

class TestUserCheckMode:
    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_create_check_mode(self, mock_am, mock_gcm):
        mod, res = _make_module({}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = None

        user.run_module()

        assert res['exit']['changed'] is True
        client.create_user.assert_not_called()

    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_delete_check_mode(self, mock_am, mock_gcm):
        mod, res = _make_module({'state': 'absent'}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {**EXISTING_USER}

        user.run_module()

        assert res['exit']['changed'] is True
        client.delete_user.assert_not_called()

    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_update_check_mode(self, mock_am, mock_gcm):
        mod, res = _make_module({'email': 'new@example.com'}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {**EXISTING_USER}

        user.run_module()

        assert res['exit']['changed'] is True
        client.update_user.assert_not_called()


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

class TestUserErrors:
    @patch.object(user, 'get_client_from_module')
    @patch.object(user, 'AnsibleModule')
    def test_api_error_calls_fail_json(self, mock_am, mock_gcm):
        from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError

        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.side_effect = PocketIDError('API down')

        with pytest.raises(SystemExit):
            user.run_module()

        assert 'API down' in res['fail']['msg']
