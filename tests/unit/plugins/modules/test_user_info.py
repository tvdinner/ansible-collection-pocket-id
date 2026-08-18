# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.pocket_id.plugins.modules import user_info


BASE_PARAMS = {
    'pocket_id_url': 'https://id.example.com',
    'pocket_id_api_key': 'test-key',
    'validate_certs': True,
    'timeout': 30,
    'username': None,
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
}


# ---------------------------------------------------------------------------
# Get specific user
# ---------------------------------------------------------------------------

class TestUserInfoSpecific:
    @patch.object(user_info, 'get_client_from_module')
    @patch.object(user_info, 'AnsibleModule')
    def test_get_existing_user(self, mock_am, mock_gcm):
        mod, res = _make_module({'username': 'jsmith'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = {**EXISTING_USER}
        client.get_user_by_id.return_value = {
            **EXISTING_USER,
            'userGroups': [],
        }

        user_info.run_module()

        assert res['exit']['changed'] is False
        assert res['exit']['user']['username'] == 'jsmith'

    @patch.object(user_info, 'get_client_from_module')
    @patch.object(user_info, 'AnsibleModule')
    def test_user_not_found_fails(self, mock_am, mock_gcm):
        mod, res = _make_module({'username': 'nobody'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.return_value = None

        with pytest.raises(SystemExit):
            user_info.run_module()

        assert 'not found' in res['fail']['msg']


# ---------------------------------------------------------------------------
# List all users
# ---------------------------------------------------------------------------

class TestUserInfoList:
    @patch.object(user_info, 'get_client_from_module')
    @patch.object(user_info, 'AnsibleModule')
    def test_list_all_users(self, mock_am, mock_gcm):
        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.list_users.return_value = [EXISTING_USER]

        user_info.run_module()

        assert res['exit']['changed'] is False
        assert len(res['exit']['users']) == 1


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

class TestUserInfoErrors:
    @patch.object(user_info, 'get_client_from_module')
    @patch.object(user_info, 'AnsibleModule')
    def test_api_error(self, mock_am, mock_gcm):
        from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError

        mod, res = _make_module({'username': 'jsmith'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user.side_effect = PocketIDError('timeout')

        with pytest.raises(SystemExit):
            user_info.run_module()

        assert 'timeout' in res['fail']['msg']
