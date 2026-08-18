# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

from unittest.mock import MagicMock, patch

from ansible_collections.tvdinner.pocket_id.plugins.module_utils.common import (
    pocket_id_argument_spec,
    normalize_list,
    normalize_oidc_client,
    normalize_user,
    normalize_user_group,
    calculate_diff,
    get_client_from_module,
    lists_equal,
    get_ids_from_names,
    get_names_from_ids,
)


# ---------------------------------------------------------------------------
# pocket_id_argument_spec
# ---------------------------------------------------------------------------

class TestPocketIDArgumentSpec:
    def test_returns_required_keys(self):
        spec = pocket_id_argument_spec()
        assert 'pocket_id_url' in spec
        assert 'pocket_id_api_key' in spec
        assert 'validate_certs' in spec
        assert 'timeout' in spec

    def test_api_key_is_no_log(self):
        spec = pocket_id_argument_spec()
        assert spec['pocket_id_api_key']['no_log'] is True

    def test_defaults(self):
        spec = pocket_id_argument_spec()
        assert spec['validate_certs']['default'] is True
        assert spec['timeout']['default'] == 30


# ---------------------------------------------------------------------------
# normalize_list
# ---------------------------------------------------------------------------

class TestNormalizeList:
    def test_none_returns_empty(self):
        assert normalize_list(None) == []

    def test_deduplicates_and_sorts(self):
        assert normalize_list(['c', 'a', 'b', 'a']) == ['a', 'b', 'c']

    def test_already_sorted(self):
        assert normalize_list(['a', 'b']) == ['a', 'b']

    def test_empty_list(self):
        assert normalize_list([]) == []


# ---------------------------------------------------------------------------
# normalize_oidc_client
# ---------------------------------------------------------------------------

class TestNormalizeOIDCClient:
    def test_none_returns_none(self):
        assert normalize_oidc_client(None) is None

    def test_extracts_fields(self):
        client = {
            'id': 'uuid1',
            'clientId': 'app1',
            'name': 'My App',
            'callbackURLs': ['https://a.com', 'https://b.com'],
            'logoutURLs': ['https://a.com/logout'],
            'isPublic': True,
            'pkceEnabled': False,
            'extra_field': 'ignored',
        }
        result = normalize_oidc_client(client)
        assert result['clientId'] == 'app1'
        assert result['name'] == 'My App'
        assert result['callbackURLs'] == ['https://a.com', 'https://b.com']
        assert result['isPublic'] is True
        assert 'extra_field' not in result
        assert 'id' not in result

    def test_defaults_booleans(self):
        result = normalize_oidc_client({'clientId': 'x'})
        assert result['isPublic'] is False
        assert result['pkceEnabled'] is False


# ---------------------------------------------------------------------------
# normalize_user
# ---------------------------------------------------------------------------

class TestNormalizeUser:
    def test_none_returns_none(self):
        assert normalize_user(None) is None

    def test_extracts_fields(self):
        user = {
            'id': 'uid1',
            'username': 'joe',
            'email': 'joe@example.com',
            'firstName': 'Joe',
            'lastName': 'Stump',
            'isAdmin': True,
            'disabled': False,
            'extra': 'ignored',
        }
        result = normalize_user(user)
        assert result['username'] == 'joe'
        assert result['isAdmin'] is True
        assert 'id' not in result
        assert 'extra' not in result

    def test_defaults_booleans(self):
        result = normalize_user({'username': 'x'})
        assert result['isAdmin'] is False
        assert result['disabled'] is False


# ---------------------------------------------------------------------------
# normalize_user_group
# ---------------------------------------------------------------------------

class TestNormalizeUserGroup:
    def test_none_returns_none(self):
        assert normalize_user_group(None) is None

    def test_extracts_fields(self):
        group = {'id': 'g1', 'name': 'admins', 'friendlyName': 'Admins', 'users': []}
        result = normalize_user_group(group)
        assert result == {'name': 'admins', 'friendlyName': 'Admins'}


# ---------------------------------------------------------------------------
# calculate_diff
# ---------------------------------------------------------------------------

class TestCalculateDiff:
    def test_returns_diff_when_enabled(self):
        module = MagicMock()
        module._diff = True
        result = calculate_diff({'a': 1}, {'a': 2}, module)
        assert result == {'before': {'a': 1}, 'after': {'a': 2}}

    def test_returns_empty_when_disabled(self):
        module = MagicMock()
        module._diff = False
        result = calculate_diff({'a': 1}, {'a': 2}, module)
        assert result == {}


# ---------------------------------------------------------------------------
# get_client_from_module
# ---------------------------------------------------------------------------

class TestGetClientFromModule:
    @patch('ansible_collections.tvdinner.pocket_id.plugins.module_utils.client.PocketIDClient')
    def test_creates_client_with_params(self, mock_cls):
        module = MagicMock()
        module.params = {
            'pocket_id_url': 'https://id.example.com',
            'pocket_id_api_key': 'secret',
            'validate_certs': False,
            'timeout': 15,
        }
        get_client_from_module(module)
        mock_cls.assert_called_once_with(
            url='https://id.example.com',
            token='secret',
            validate_certs=False,
            timeout=15,
        )


# ---------------------------------------------------------------------------
# lists_equal
# ---------------------------------------------------------------------------

class TestListsEqual:
    def test_equal_same_order(self):
        assert lists_equal(['a', 'b'], ['a', 'b']) is True

    def test_equal_different_order(self):
        assert lists_equal(['b', 'a'], ['a', 'b']) is True

    def test_not_equal(self):
        assert lists_equal(['a'], ['a', 'b']) is False

    def test_none_vs_empty(self):
        assert lists_equal(None, []) is True

    def test_both_none(self):
        assert lists_equal(None, None) is True


# ---------------------------------------------------------------------------
# get_ids_from_names
# ---------------------------------------------------------------------------

class TestGetIDsFromNames:
    def test_maps_names_to_ids(self):
        items = [
            {'id': '1', 'username': 'joe'},
            {'id': '2', 'username': 'jane'},
        ]
        result = get_ids_from_names(items, 'username', ['joe', 'jane'])
        assert result == ['1', '2']

    def test_skips_missing_names(self):
        items = [{'id': '1', 'username': 'joe'}]
        result = get_ids_from_names(items, 'username', ['joe', 'missing'])
        assert result == ['1']

    def test_empty_names(self):
        items = [{'id': '1', 'username': 'joe'}]
        result = get_ids_from_names(items, 'username', [])
        assert result == []


# ---------------------------------------------------------------------------
# get_names_from_ids
# ---------------------------------------------------------------------------

class TestGetNamesFromIDs:
    def test_maps_ids_to_names(self):
        items = [
            {'id': '1', 'name': 'admins'},
            {'id': '2', 'name': 'users'},
        ]
        result = get_names_from_ids(items, 'name', ['1', '2'])
        assert result == ['admins', 'users']

    def test_skips_missing_ids(self):
        items = [{'id': '1', 'name': 'admins'}]
        result = get_names_from_ids(items, 'name', ['1', '999'])
        assert result == ['admins']
