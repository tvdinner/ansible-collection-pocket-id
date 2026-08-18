# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.pocket_id.plugins.modules import user_group_info


BASE_PARAMS = {
    'pocket_id_url': 'https://id.example.com',
    'pocket_id_api_key': 'test-key',
    'validate_certs': True,
    'timeout': 30,
    'name': None,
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
# Get specific group
# ---------------------------------------------------------------------------

class TestUserGroupInfoSpecific:
    @patch.object(user_group_info, 'get_client_from_module')
    @patch.object(user_group_info, 'AnsibleModule')
    def test_get_existing_group(self, mock_am, mock_gcm):
        mod, res = _make_module({'name': 'developers'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = {**EXISTING_GROUP}
        client.get_user_group_by_id.return_value = {
            **EXISTING_GROUP,
            'users': [],
            'allowedOidcClients': [],
        }

        user_group_info.run_module()

        assert res['exit']['changed'] is False
        assert res['exit']['group']['name'] == 'developers'

    @patch.object(user_group_info, 'get_client_from_module')
    @patch.object(user_group_info, 'AnsibleModule')
    def test_group_not_found_fails(self, mock_am, mock_gcm):
        mod, res = _make_module({'name': 'nonexistent'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.return_value = None

        with pytest.raises(SystemExit):
            user_group_info.run_module()

        assert 'not found' in res['fail']['msg']


# ---------------------------------------------------------------------------
# List all groups
# ---------------------------------------------------------------------------

class TestUserGroupInfoList:
    @patch.object(user_group_info, 'get_client_from_module')
    @patch.object(user_group_info, 'AnsibleModule')
    def test_list_all_groups(self, mock_am, mock_gcm):
        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.list_user_groups.return_value = [EXISTING_GROUP]

        user_group_info.run_module()

        assert res['exit']['changed'] is False
        assert len(res['exit']['groups']) == 1


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

class TestUserGroupInfoErrors:
    @patch.object(user_group_info, 'get_client_from_module')
    @patch.object(user_group_info, 'AnsibleModule')
    def test_api_error(self, mock_am, mock_gcm):
        from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError

        mod, res = _make_module({'name': 'developers'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_user_group.side_effect = PocketIDError('connection reset')

        with pytest.raises(SystemExit):
            user_group_info.run_module()

        assert 'connection reset' in res['fail']['msg']
