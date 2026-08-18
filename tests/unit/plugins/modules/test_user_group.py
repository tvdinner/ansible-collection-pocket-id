# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.pocket_id.plugins.modules import user_group


BASE_PARAMS = {
    'pocket_id_url': 'https://id.example.com',
    'pocket_id_api_key': 'test-key',
    'validate_certs': True,
    'timeout': 30,
    'name': 'developers',
    'state': 'present',
    'friendly_name': 'Development Team',
    'users': None,
    'allowed_clients': None,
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


EXISTING_GROUP = {
    'id': 'gid1',
    'name': 'developers',
    'friendlyName': 'Development Team',
}


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

class TestUserGroupCreate:
    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_create_new_group(self, mock_am, mock_gcm):
        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = None
        client.create_user_group.return_value = {**EXISTING_GROUP}
        client.get_user_group_by_id.return_value = {**EXISTING_GROUP, 'users': [], 'allowedOidcClients': []}

        user_group.run_module()

        assert res['exit']['changed'] is True
        assert res['exit']['group']['name'] == 'developers'
        client.create_user_group.assert_called_once()

    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_create_group_with_users(self, mock_am, mock_gcm):
        mod, res = _make_module({'users': ['joe']})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = None
        client.create_user_group.return_value = {**EXISTING_GROUP}
        # First call: sync_group_users gets current users (empty for new group)
        # Second call: final refresh after sync
        client.get_user_group_by_id.side_effect = [
            {**EXISTING_GROUP, 'users': [], 'allowedOidcClients': []},
            {**EXISTING_GROUP, 'users': [{'username': 'joe', 'id': 'uid1'}], 'allowedOidcClients': []},
        ]
        client.list_users.return_value = [{'id': 'uid1', 'username': 'joe'}]

        user_group.run_module()

        assert res['exit']['changed'] is True
        client.set_group_users.assert_called_once_with('gid1', ['uid1'])

    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_create_group_with_allowed_clients(self, mock_am, mock_gcm):
        mod, res = _make_module({'allowed_clients': ['grafana']})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = None
        client.create_user_group.return_value = {**EXISTING_GROUP}
        # First call: sync_allowed_clients gets current clients (empty for new group)
        # Second call: final refresh after sync
        client.get_user_group_by_id.side_effect = [
            {**EXISTING_GROUP, 'users': [], 'allowedOidcClients': []},
            {**EXISTING_GROUP, 'users': [], 'allowedOidcClients': [{'clientId': 'grafana', 'id': 'cid1'}]},
        ]
        client.list_oidc_clients.return_value = [{'id': 'cid1', 'clientId': 'grafana'}]

        user_group.run_module()

        assert res['exit']['changed'] is True
        client.set_group_allowed_oidc_clients.assert_called_once_with('gid1', ['cid1'])


# ---------------------------------------------------------------------------
# Idempotent
# ---------------------------------------------------------------------------

class TestUserGroupIdempotent:
    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_no_change_when_group_matches(self, mock_am, mock_gcm):
        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = {**EXISTING_GROUP}

        user_group.run_module()

        assert res['exit']['changed'] is False
        assert res['exit']['group']['name'] == 'developers'
        client.update_user_group.assert_not_called()


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

class TestUserGroupUpdate:
    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_update_friendly_name(self, mock_am, mock_gcm):
        mod, res = _make_module({'friendly_name': 'New Name'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = {**EXISTING_GROUP}
        client.update_user_group.return_value = {**EXISTING_GROUP, 'friendlyName': 'New Name'}

        user_group.run_module()

        assert res['exit']['changed'] is True
        client.update_user_group.assert_called_once()

    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_sync_users_adds_and_removes(self, mock_am, mock_gcm):
        mod, res = _make_module({'users': ['new-user']})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = {**EXISTING_GROUP}
        client.get_user_group_by_id.return_value = {
            **EXISTING_GROUP,
            'users': [{'username': 'old-user', 'id': 'uid-old'}],
            'allowedOidcClients': [],
        }
        client.list_users.return_value = [
            {'id': 'uid-old', 'username': 'old-user'},
            {'id': 'uid-new', 'username': 'new-user'},
        ]

        user_group.run_module()

        assert res['exit']['changed'] is True
        client.set_group_users.assert_called_once_with('gid1', ['uid-new'])

    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_sync_allowed_clients_adds_and_removes(self, mock_am, mock_gcm):
        mod, res = _make_module({'allowed_clients': ['portainer']})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = {**EXISTING_GROUP}
        client.get_user_group_by_id.return_value = {
            **EXISTING_GROUP,
            'users': [],
            'allowedOidcClients': [{'clientId': 'grafana', 'id': 'cid-old'}],
        }
        client.list_oidc_clients.return_value = [
            {'id': 'cid-old', 'clientId': 'grafana'},
            {'id': 'cid-new', 'clientId': 'portainer'},
        ]

        user_group.run_module()

        assert res['exit']['changed'] is True
        client.set_group_allowed_oidc_clients.assert_called_once_with('gid1', ['cid-new'])


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

class TestUserGroupDelete:
    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_delete_existing_group(self, mock_am, mock_gcm):
        mod, res = _make_module({'state': 'absent'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = {**EXISTING_GROUP}

        user_group.run_module()

        assert res['exit']['changed'] is True
        client.delete_user_group.assert_called_once_with('gid1')

    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_delete_nonexistent_group_no_change(self, mock_am, mock_gcm):
        mod, res = _make_module({'state': 'absent'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = None

        user_group.run_module()

        assert res['exit']['changed'] is False
        client.delete_user_group.assert_not_called()


# ---------------------------------------------------------------------------
# Check mode
# ---------------------------------------------------------------------------

class TestUserGroupCheckMode:
    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_create_check_mode(self, mock_am, mock_gcm):
        mod, res = _make_module({}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = None

        user_group.run_module()

        assert res['exit']['changed'] is True
        client.create_user_group.assert_not_called()

    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_delete_check_mode(self, mock_am, mock_gcm):
        mod, res = _make_module({'state': 'absent'}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = {**EXISTING_GROUP}

        user_group.run_module()

        assert res['exit']['changed'] is True
        client.delete_user_group.assert_not_called()

    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_update_check_mode(self, mock_am, mock_gcm):
        mod, res = _make_module({'friendly_name': 'Changed'}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = {**EXISTING_GROUP}

        user_group.run_module()

        assert res['exit']['changed'] is True
        client.update_user_group.assert_not_called()

    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_sync_users_check_mode(self, mock_am, mock_gcm):
        mod, res = _make_module({'users': ['new-user']}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = {**EXISTING_GROUP}
        client.get_user_group_by_id.return_value = {
            **EXISTING_GROUP,
            'users': [],
            'allowedOidcClients': [],
        }
        client.list_users.return_value = [{'id': 'uid1', 'username': 'new-user'}]

        user_group.run_module()

        assert res['exit']['changed'] is True
        client.set_group_users.assert_not_called()


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

class TestUserGroupErrors:
    @patch.object(user_group, 'get_client_from_module')
    @patch.object(user_group, 'AnsibleModule')
    def test_api_error_calls_fail_json(self, mock_am, mock_gcm):
        from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError

        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.side_effect = PocketIDError('server error')

        with pytest.raises(SystemExit):
            user_group.run_module()

        assert 'server error' in res['fail']['msg']
