# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.pocket_id.plugins.modules import oidc_client_info


BASE_PARAMS = {
    'pocket_id_url': 'https://id.example.com',
    'pocket_id_api_key': 'test-key',
    'validate_certs': True,
    'timeout': 30,
    'client_id': None,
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


EXISTING_CLIENT = {
    'id': 'uuid1',
    'clientId': 'my-app',
    'name': 'My Application',
    'callbackURLs': ['https://myapp.example.com/callback'],
    'isPublic': False,
    'pkceEnabled': False,
}


# ---------------------------------------------------------------------------
# Get specific client
# ---------------------------------------------------------------------------

class TestOIDCClientInfoSpecific:
    @patch.object(oidc_client_info, 'get_client_from_module')
    @patch.object(oidc_client_info, 'AnsibleModule')
    def test_get_existing_client(self, mock_am, mock_gcm):
        mod, res = _make_module({'client_id': 'my-app'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT}

        oidc_client_info.run_module()

        assert res['exit']['changed'] is False
        assert res['exit']['client']['clientId'] == 'my-app'

    @patch.object(oidc_client_info, 'get_client_from_module')
    @patch.object(oidc_client_info, 'AnsibleModule')
    def test_client_not_found_fails(self, mock_am, mock_gcm):
        mod, res = _make_module({'client_id': 'nonexistent'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = None

        with pytest.raises(SystemExit):
            oidc_client_info.run_module()

        assert 'not found' in res['fail']['msg']


# ---------------------------------------------------------------------------
# List all clients
# ---------------------------------------------------------------------------

class TestOIDCClientInfoList:
    @patch.object(oidc_client_info, 'get_client_from_module')
    @patch.object(oidc_client_info, 'AnsibleModule')
    def test_list_all_clients(self, mock_am, mock_gcm):
        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.list_oidc_clients.return_value = [EXISTING_CLIENT]

        oidc_client_info.run_module()

        assert res['exit']['changed'] is False
        assert len(res['exit']['clients']) == 1


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

class TestOIDCClientInfoErrors:
    @patch.object(oidc_client_info, 'get_client_from_module')
    @patch.object(oidc_client_info, 'AnsibleModule')
    def test_api_error(self, mock_am, mock_gcm):
        from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError

        mod, res = _make_module({'client_id': 'my-app'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.side_effect = PocketIDError('ssl error')

        with pytest.raises(SystemExit):
            oidc_client_info.run_module()

        assert 'ssl error' in res['fail']['msg']
