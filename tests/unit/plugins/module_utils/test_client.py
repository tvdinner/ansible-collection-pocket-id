# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import json
import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import (
    PocketIDClient,
    PocketIDError,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _client():
    return PocketIDClient(
        url='https://id.example.com',
        token='test-key',
        validate_certs=False,
        timeout=10,
    )


def _mock_response(status, body):
    """Return a mock HTTP response object."""
    resp = MagicMock()
    resp.status = status
    resp.read.return_value = json.dumps(body).encode('utf-8') if body is not None else b''
    return resp


# ---------------------------------------------------------------------------
# Constructor / headers
# ---------------------------------------------------------------------------

class TestPocketIDClientInit:
    def test_base_url_trailing_slash_stripped(self):
        c = PocketIDClient('https://id.example.com/', 'key')
        assert c.base_url == 'https://id.example.com'

    def test_headers_contain_api_key(self):
        c = _client()
        headers = c._auth_headers()
        assert headers == {'X-API-KEY': 'test-key'}


# ---------------------------------------------------------------------------
# _make_request
# ---------------------------------------------------------------------------

class TestMakeRequest:
    @patch.object(PocketIDClient, '__init__', lambda self, *a, **kw: None)
    def _build(self):
        c = PocketIDClient.__new__(PocketIDClient)
        c.base_url = 'https://id.example.com'
        c.token = 'key'
        c.auth_style = 'header'
        c.auth_header_name = 'X-API-KEY'
        c.validate_certs = False
        c.timeout = 10
        c._request = MagicMock()
        return c

    def test_get_parses_json(self):
        c = self._build()
        c._request.open.return_value = _mock_response(200, {'id': '1'})
        result = c.request('GET', '/api/users')
        assert result == {'id': '1'}

    def test_204_returns_none(self):
        c = self._build()
        c._request.open.return_value = _mock_response(204, None)
        result = c.request('DELETE', '/api/users/1')
        assert result is None

    def test_query_params_appended(self):
        c = self._build()
        c._request.open.return_value = _mock_response(200, [])
        c.request('GET', '/api/users', params={'page': 1})
        call_args = c._request.open.call_args
        url = call_args.kwargs.get('url', '')
        assert 'page=1' in url

    def test_http_error_raises_pocket_id_error(self):
        from ansible.module_utils.six.moves.urllib.error import HTTPError
        c = self._build()
        err = HTTPError(
            'https://id.example.com/api/users',
            404,
            'Not Found',
            {},
            MagicMock(read=MagicMock(return_value=json.dumps({'message': 'not found'}).encode())),
        )
        err.read = MagicMock(return_value=json.dumps({'message': 'not found'}).encode())
        c._request.open.side_effect = err
        with pytest.raises(PocketIDError) as exc_info:
            c.request('GET', '/api/users/bad')
        assert exc_info.value.status_code == 404

    def test_url_error_raises_pocket_id_error(self):
        from ansible.module_utils.six.moves.urllib.error import URLError
        c = self._build()
        c._request.open.side_effect = URLError('connection refused')
        with pytest.raises(PocketIDError, match='Connection error'):
            c.request('GET', '/api/users')

    def test_unexpected_error_raises_pocket_id_error(self):
        c = self._build()
        c._request.open.side_effect = RuntimeError('boom')
        with pytest.raises(PocketIDError, match='Unexpected error'):
            c.request('GET', '/api/users')


# ---------------------------------------------------------------------------
# OIDC client methods
# ---------------------------------------------------------------------------

class TestOIDCClientMethods:
    def setup_method(self):
        self.client = _client()
        self.client.request = MagicMock()

    def test_list_oidc_clients_single_page(self):
        self.client.request.return_value = {
            'data': [{'id': '1', 'clientId': 'app1'}],
            'pagination': {'totalPages': 1},
        }
        result = self.client.list_oidc_clients()
        assert len(result) == 1
        assert result[0]['clientId'] == 'app1'

    def test_list_oidc_clients_multi_page(self):
        self.client.request.side_effect = [
            {'data': [{'id': '1'}], 'pagination': {'totalPages': 2}},
            {'data': [{'id': '2'}], 'pagination': {'totalPages': 2}},
        ]
        result = self.client.list_oidc_clients()
        assert len(result) == 2

    def test_get_oidc_client_found_fast_path(self):
        self.client.request.return_value = {'id': 'uuid1', 'clientId': 'app'}
        result = self.client.get_oidc_client('app')
        assert result['clientId'] == 'app'

    def test_get_oidc_client_fallback_to_list(self):
        def side_effect(method, endpoint, **kwargs):
            if endpoint == '/api/oidc/clients/app':
                raise PocketIDError('not found', status_code=404)
            return {
                'data': [{'id': 'app', 'clientId': 'app'}],
                'pagination': {'totalPages': 1},
            }
        self.client.request.side_effect = side_effect
        result = self.client.get_oidc_client('app')
        assert result is not None

    def test_get_oidc_client_not_found(self):
        def side_effect(method, endpoint, **kwargs):
            if '/api/oidc/clients/missing' in endpoint:
                raise PocketIDError('not found', status_code=404)
            return {'data': [], 'pagination': {'totalPages': 1}}
        self.client.request.side_effect = side_effect
        result = self.client.get_oidc_client('missing')
        assert result is None

    def test_create_oidc_client_generates_secret(self):
        self.client.request.side_effect = [
            {'id': 'uuid1', 'clientId': 'new-app'},
            {'secret': 's3cret'},
        ]
        result = self.client.create_oidc_client({'name': 'new-app'})
        assert result['clientSecret'] == 's3cret'

    def test_update_oidc_client(self):
        self.client.request.return_value = {'id': 'uuid1', 'name': 'updated'}
        result = self.client.update_oidc_client('uuid1', {'name': 'updated'})
        assert result['name'] == 'updated'

    def test_delete_oidc_client(self):
        self.client.request.return_value = None
        self.client.delete_oidc_client('uuid1')
        self.client.request.assert_called_once_with('DELETE', '/api/oidc/clients/uuid1')


# ---------------------------------------------------------------------------
# User methods
# ---------------------------------------------------------------------------

class TestUserMethods:
    def setup_method(self):
        self.client = _client()
        self.client.request = MagicMock()

    def test_list_users_unwraps_data(self):
        self.client.request.return_value = {'data': [{'id': '1', 'username': 'joe'}]}
        result = self.client.list_users()
        assert result == [{'id': '1', 'username': 'joe'}]

    def test_get_user_found(self):
        self.client.request.return_value = {'data': [{'id': '1', 'username': 'joe'}]}
        result = self.client.get_user('joe')
        assert result['username'] == 'joe'

    def test_get_user_not_found(self):
        self.client.request.return_value = {'data': []}
        result = self.client.get_user('nobody')
        assert result is None

    def test_create_user(self):
        self.client.request.return_value = {'id': '1', 'username': 'new'}
        result = self.client.create_user({'username': 'new'})
        assert result['username'] == 'new'

    def test_delete_user(self):
        self.client.request.return_value = None
        self.client.delete_user('uid1')
        self.client.request.assert_called_once_with('DELETE', '/api/users/uid1')


# ---------------------------------------------------------------------------
# User group methods
# ---------------------------------------------------------------------------

class TestUserGroupMethods:
    def setup_method(self):
        self.client = _client()
        self.client.request = MagicMock()

    def test_list_user_groups_unwraps_data(self):
        self.client.request.return_value = {'data': [{'id': '1', 'name': 'admins'}]}
        result = self.client.list_user_groups()
        assert result == [{'id': '1', 'name': 'admins'}]

    def test_get_user_group_found(self):
        self.client.request.return_value = {'data': [{'id': '1', 'name': 'admins'}]}
        result = self.client.get_user_group('admins')
        assert result['name'] == 'admins'

    def test_get_user_group_not_found(self):
        self.client.request.return_value = {'data': []}
        result = self.client.get_user_group('nope')
        assert result is None

    def test_set_group_users(self):
        self.client.request.return_value = None
        self.client.set_group_users('gid', ['uid1', 'uid2'])
        self.client.request.assert_called_once_with(
            'PUT', '/api/user-groups/gid/users', data={'userIds': ['uid1', 'uid2']}
        )

    def test_set_group_users_empty_clears_membership(self):
        self.client.request.return_value = None
        self.client.set_group_users('gid', [])
        self.client.request.assert_called_once_with(
            'PUT', '/api/user-groups/gid/users', data={'userIds': []}
        )

    def test_set_user_groups(self):
        self.client.request.return_value = None
        self.client.set_user_groups('uid', ['gid1', 'gid2'])
        self.client.request.assert_called_once_with(
            'PUT', '/api/users/uid/user-groups', data={'userGroupIds': ['gid1', 'gid2']}
        )


# ---------------------------------------------------------------------------
# Custom claims methods
# ---------------------------------------------------------------------------

class TestCustomClaimsMethods:
    def setup_method(self):
        self.client = _client()
        self.client.request = MagicMock()

    def test_get_user_custom_claims(self):
        self.client.request.return_value = {
            'id': '1',
            'customClaims': [{'key': 'role', 'value': 'admin'}],
        }
        result = self.client.get_user_custom_claims('1')
        assert result == [{'key': 'role', 'value': 'admin'}]

    def test_set_user_custom_claims(self):
        claims = [{'key': 'role', 'value': 'admin'}]
        self.client.request.return_value = claims
        self.client.set_user_custom_claims('uid1', claims)
        self.client.request.assert_called_once_with(
            'PUT', '/api/custom-claims/user/uid1', data=claims
        )

    def test_get_group_custom_claims(self):
        self.client.request.return_value = {
            'id': '1',
            'customClaims': [{'key': 'tier', 'value': 'gold'}],
        }
        result = self.client.get_group_custom_claims('1')
        assert result == [{'key': 'tier', 'value': 'gold'}]

    def test_set_group_custom_claims(self):
        claims = [{'key': 'tier', 'value': 'gold'}]
        self.client.request.return_value = claims
        self.client.set_group_custom_claims('gid1', claims)
        self.client.request.assert_called_once_with(
            'PUT', '/api/custom-claims/user-group/gid1', data=claims
        )


# ---------------------------------------------------------------------------
# Allowed clients for groups
# ---------------------------------------------------------------------------

class TestAllowedClientsMethods:
    def setup_method(self):
        self.client = _client()
        self.client.request = MagicMock()

    def test_get_group_allowed_clients(self):
        self.client.request.return_value = {
            'id': 'gid',
            'allowedOidcClients': [{'id': 'cid1', 'clientId': 'app1'}],
        }
        result = self.client.get_group_allowed_clients('gid')
        assert len(result) == 1
        assert result[0]['clientId'] == 'app1'

    def test_set_group_allowed_oidc_clients(self):
        self.client.request.return_value = None
        self.client.set_group_allowed_oidc_clients('gid', ['cid1', 'cid2'])
        self.client.request.assert_called_once_with(
            'PUT',
            '/api/user-groups/gid/allowed-oidc-clients',
            data={'oidcClientIds': ['cid1', 'cid2']},
        )

    def test_set_client_allowed_user_groups(self):
        self.client.request.return_value = None
        self.client.set_client_allowed_user_groups('cid', ['gid1', 'gid2'])
        self.client.request.assert_called_once_with(
            'PUT',
            '/api/oidc/clients/cid/allowed-user-groups',
            data={'userGroupIds': ['gid1', 'gid2']},
        )

    def test_set_client_allowed_user_groups_empty_clears_restriction(self):
        self.client.request.return_value = None
        self.client.set_client_allowed_user_groups('cid', [])
        self.client.request.assert_called_once_with(
            'PUT',
            '/api/oidc/clients/cid/allowed-user-groups',
            data={'userGroupIds': []},
        )


# ---------------------------------------------------------------------------
# PocketIDError
# ---------------------------------------------------------------------------

class TestPocketIDError:
    def test_attributes(self):
        e = PocketIDError('bad', status_code=500, response={'detail': 'fail'})
        assert str(e) == 'bad'
        assert e.status_code == 500
        assert e.response == {'detail': 'fail'}

    def test_defaults(self):
        e = PocketIDError('oops')
        assert e.status_code is None
        assert e.response is None


def test_request_disables_netrc():
    """The client authenticates with its explicit token; a ~/.netrc entry for
    the same host must never override it (ansible fetch_url reads ~/.netrc by
    default and replaces the Authorization header with Basic auth)."""
    with patch(
        'ansible_collections.tvdinner.core.plugins.module_utils.client.Request'
    ) as req_cls:
        PocketIDClient('https://id.example.com/', 'tok')
    req_cls.assert_called_once_with(use_netrc=False)


class TestUploadClientLogo:
    """upload_client_logo drives the raw Request path (multipart, not JSON)."""

    def test_uploads_downloaded_image_with_api_key_header(self):
        client = _client()
        download = MagicMock()
        download.read.return_value = b'\x89PNG'
        with patch(
            'ansible_collections.tvdinner.pocket_id.plugins.module_utils.client.Request'
        ) as req_cls, patch.object(client._request, 'open') as upload:
            req_cls.return_value.open.return_value = download
            client.upload_client_logo('uuid-1', 'https://cdn.example.com/app.png')

        kwargs = upload.call_args[1]
        assert kwargs['method'] == 'POST'
        assert kwargs['url'] == 'https://id.example.com/api/oidc/clients/uuid-1/logo'
        assert kwargs['headers']['X-API-KEY'] == 'test-key'
        assert kwargs['headers']['Content-Type'].startswith('multipart/form-data; boundary=')
        assert b'\x89PNG' in kwargs['data']
        assert b'filename="logo.png"' in kwargs['data']

    def test_download_failure_is_pocket_id_error(self):
        client = _client()
        with patch(
            'ansible_collections.tvdinner.pocket_id.plugins.module_utils.client.Request'
        ) as req_cls:
            req_cls.return_value.open.side_effect = OSError('unreachable')
            with pytest.raises(PocketIDError, match='Failed to download logo'):
                client.upload_client_logo('uuid-1', 'https://cdn.example.com/app.svg')
