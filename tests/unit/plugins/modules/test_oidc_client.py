# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest
from unittest.mock import patch, MagicMock

from ansible_collections.tvdinner.pocket_id.plugins.modules import oidc_client


BASE_PARAMS = {
    'pocket_id_url': 'https://id.example.com',
    'pocket_id_api_key': 'test-key',
    'validate_certs': True,
    'timeout': 30,
    'client_id': 'my-app',
    'name': 'My Application',
    'state': 'present',
    'callback_urls': ['https://myapp.example.com/callback'],
    'logout_urls': ['https://myapp.example.com/logout'],
    'is_public': False,
    'pkce_enabled': False,
    # Mirrors what Ansible hands the module when the playbook stays silent:
    # None, not []. A playbook that never mentions these must not be read as
    # "make them empty".
    'allowed_groups': None,
    'regenerate_secret': False,
    'launch_url': None,
    'logo_url': None,
    'force_logo_update': False,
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
    'logoutCallbackURLs': ['https://myapp.example.com/logout'],
    'isPublic': False,
    'pkceEnabled': False,
    'hasLogo': False,
    'allowedUserGroups': [],
    'launchURL': None,
}


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------

class TestOIDCClientCreate:
    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_create_new_client(self, mock_am, mock_gcm):
        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = None
        client.create_oidc_client.return_value = {
            **EXISTING_CLIENT,
            'clientSecret': 'generated-secret',
        }

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        assert res['exit']['created'] is True
        client.create_oidc_client.assert_called_once()

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_create_with_allowed_groups(self, mock_am, mock_gcm):
        mod, res = _make_module({'allowed_groups': ['admins']})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = None
        client.create_oidc_client.return_value = {**EXISTING_CLIENT}
        client.list_user_groups.return_value = [{'id': 'gid1', 'name': 'admins'}]
        client.get_oidc_client_by_id.return_value = {
            **EXISTING_CLIENT,
            'allowedUserGroups': [{'id': 'gid1', 'name': 'admins'}],
        }

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        client.set_client_allowed_user_groups.assert_called_once_with('uuid1', ['gid1'])

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_create_with_logo(self, mock_am, mock_gcm):
        mod, res = _make_module({'logo_url': 'https://cdn.example.com/logo.png'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = None
        client.create_oidc_client.return_value = {**EXISTING_CLIENT}

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        client.upload_client_logo.assert_called_once_with('uuid1', 'https://cdn.example.com/logo.png')

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_create_handles_400_as_existing(self, mock_am, mock_gcm):
        from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError

        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = None
        client.create_oidc_client.side_effect = PocketIDError('exists', status_code=400)

        oidc_client.run_module()

        assert res['exit']['changed'] is False
        assert res['exit']['created'] is False


# ---------------------------------------------------------------------------
# Idempotent
# ---------------------------------------------------------------------------

class TestOIDCClientIdempotent:
    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_no_change_when_client_matches(self, mock_am, mock_gcm):
        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT}

        oidc_client.run_module()

        assert res['exit']['changed'] is False
        assert res['exit']['client']['clientId'] == 'my-app'
        client.update_oidc_client.assert_not_called()


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------

class TestOIDCClientUpdate:
    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_update_name(self, mock_am, mock_gcm):
        mod, res = _make_module({'name': 'New Name'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT}
        client.update_oidc_client.return_value = {**EXISTING_CLIENT, 'name': 'New Name'}

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        client.update_oidc_client.assert_called_once()

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_update_callback_urls(self, mock_am, mock_gcm):
        mod, res = _make_module({'callback_urls': ['https://new.example.com/cb']})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT}
        client.update_oidc_client.return_value = {
            **EXISTING_CLIENT,
            'callbackURLs': ['https://new.example.com/cb'],
        }

        oidc_client.run_module()

        assert res['exit']['changed'] is True

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_regenerate_secret(self, mock_am, mock_gcm):
        mod, res = _make_module({'regenerate_secret': True})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT}
        client.create_oidc_client_secret.return_value = {'secret': 'new-secret'}

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        client.create_oidc_client_secret.assert_called_once_with('uuid1')
        assert res['exit']['client']['clientSecret'] == 'new-secret'

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_regenerate_secret_skipped_for_public(self, mock_am, mock_gcm):
        mod, res = _make_module({'regenerate_secret': True, 'is_public': True})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        existing = {**EXISTING_CLIENT, 'isPublic': True}
        client.get_oidc_client.return_value = existing

        oidc_client.run_module()

        client.create_oidc_client_secret.assert_not_called()

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_update_launch_url(self, mock_am, mock_gcm):
        mod, res = _make_module({'launch_url': 'https://myapp.example.com/launch'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT}
        client.update_oidc_client.return_value = {
            **EXISTING_CLIENT,
            'launchURL': 'https://myapp.example.com/launch',
        }

        oidc_client.run_module()

        assert res['exit']['changed'] is True

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_empty_launch_url_clears_it(self, mock_am, mock_gcm):
        live = {**EXISTING_CLIENT, 'launchURL': 'https://myapp.example.com/'}
        mod, res = _make_module({'launch_url': ''})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = live
        client.update_oidc_client.return_value = {**live, 'launchURL': ''}

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        sent = client.update_oidc_client.call_args[0][1]
        assert sent['launchURL'] == ''

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_omitted_launch_url_is_left_alone(self, mock_am, mock_gcm):
        """Silence must not clear a launch URL set elsewhere.

        Most service playbooks never mention launch_url. Before this was
        carried forward, each of their runs reported changed and PUT a payload
        with no launchURL, wiping whatever the UI or another run had set.
        """
        live = {**EXISTING_CLIENT, 'launchURL': 'https://myapp.example.com/'}
        mod, res = _make_module({})  # launch_url not passed
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = live
        client.update_oidc_client.return_value = live

        oidc_client.run_module()

        assert res['exit']['changed'] is False
        client.update_oidc_client.assert_not_called()

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_launch_url_converged_reports_no_change(self, mock_am, mock_gcm):
        """Passing the value already live is a no-op, not a rewrite."""
        live = {**EXISTING_CLIENT, 'launchURL': 'https://myapp.example.com/'}
        mod, res = _make_module({'launch_url': 'https://myapp.example.com/'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = live

        oidc_client.run_module()

        assert res['exit']['changed'] is False
        client.update_oidc_client.assert_not_called()

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_upload_logo_when_no_logo(self, mock_am, mock_gcm):
        mod, res = _make_module({'logo_url': 'https://cdn.example.com/logo.png'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT, 'hasLogo': False}

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        client.upload_client_logo.assert_called_once()

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_skip_logo_when_already_set(self, mock_am, mock_gcm):
        mod, res = _make_module({'logo_url': 'https://cdn.example.com/logo.png'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT, 'hasLogo': True}

        oidc_client.run_module()

        client.upload_client_logo.assert_not_called()

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_force_logo_update(self, mock_am, mock_gcm):
        mod, res = _make_module({
            'logo_url': 'https://cdn.example.com/logo.png',
            'force_logo_update': True,
        })
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT, 'hasLogo': True}

        oidc_client.run_module()

        client.upload_client_logo.assert_called_once()

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_sync_allowed_groups_adds_and_removes(self, mock_am, mock_gcm):
        mod, res = _make_module({'allowed_groups': ['new-group']})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        existing = {
            **EXISTING_CLIENT,
            'allowedUserGroups': [{'id': 'gid-old', 'name': 'old-group'}],
        }
        client.get_oidc_client.return_value = existing
        client.list_user_groups.return_value = [
            {'id': 'gid-old', 'name': 'old-group'},
            {'id': 'gid-new', 'name': 'new-group'},
        ]
        client.get_oidc_client_by_id.return_value = {
            **EXISTING_CLIENT,
            'allowedUserGroups': [{'id': 'gid-new', 'name': 'new-group'}],
        }

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        client.set_client_allowed_user_groups.assert_called_once_with('uuid1', ['gid-new'])


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

class TestOIDCClientDelete:
    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_delete_existing_client(self, mock_am, mock_gcm):
        mod, res = _make_module({'state': 'absent'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT}

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        client.delete_oidc_client.assert_called_once_with('uuid1')

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_delete_nonexistent_client_no_change(self, mock_am, mock_gcm):
        mod, res = _make_module({'state': 'absent'})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = None

        oidc_client.run_module()

        assert res['exit']['changed'] is False
        client.delete_oidc_client.assert_not_called()


# ---------------------------------------------------------------------------
# Check mode
# ---------------------------------------------------------------------------

class TestOIDCClientCheckMode:
    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_create_check_mode(self, mock_am, mock_gcm):
        mod, res = _make_module({}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = None

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        client.create_oidc_client.assert_not_called()

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_delete_check_mode(self, mock_am, mock_gcm):
        mod, res = _make_module({'state': 'absent'}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT}

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        client.delete_oidc_client.assert_not_called()

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_update_check_mode(self, mock_am, mock_gcm):
        mod, res = _make_module({'name': 'Updated App'}, check_mode=True)
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = {**EXISTING_CLIENT}

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        client.update_oidc_client.assert_not_called()


# ---------------------------------------------------------------------------
# allowed_groups: unspecified must never be read as "remove everything"
# ---------------------------------------------------------------------------

GROUP_RESTRICTED_CLIENT = {
    **EXISTING_CLIENT,
    'isGroupRestricted': True,
    'allowedUserGroups': [
        {'id': 'gid-admins', 'name': 'admins'},
        {'id': 'gid-maint', 'name': 'maintainers'},
    ],
}

ALL_GROUPS = [
    {'id': 'gid-admins', 'name': 'admins'},
    {'id': 'gid-maint', 'name': 'maintainers'},
    {'id': 'gid-devs', 'name': 'devs'},
]


class TestOIDCClientAllowedGroups:
    @staticmethod
    def _restricted_client():
        client = MagicMock()
        client.get_oidc_client.return_value = GROUP_RESTRICTED_CLIENT
        client.get_oidc_client_by_id.return_value = GROUP_RESTRICTED_CLIENT
        client.list_user_groups.return_value = ALL_GROUPS
        return client

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_omitted_touches_no_groups(self, mock_am, mock_gcm):
        """A playbook that never mentions allowed_groups must leave the
        restriction completely alone -- this is the gitea.yaml case that
        would otherwise strip admins/maintainers off the client gating login."""
        mod, res = _make_module({})  # allowed_groups defaults to None
        mock_am.return_value = mod
        client = self._restricted_client()
        mock_gcm.return_value = client

        oidc_client.run_module()

        client.set_client_allowed_user_groups.assert_not_called()
        client.list_user_groups.assert_not_called()
        assert res['exit']['changed'] is False

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_explicit_empty_list_clears_groups(self, mock_am, mock_gcm):
        """Explicitly asking for [] is a real request to drop the restriction."""
        mod, res = _make_module({'allowed_groups': []})
        mock_am.return_value = mod
        client = self._restricted_client()
        mock_gcm.return_value = client

        oidc_client.run_module()

        client.set_client_allowed_user_groups.assert_called_once_with('uuid1', [])
        assert res['exit']['changed'] is True

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_named_groups_replace_the_set(self, mock_am, mock_gcm):
        """Named groups are sent as the complete desired set: 'devs' is added
        and 'maintainers' dropped in a single replacement call."""
        mod, res = _make_module({'allowed_groups': ['admins', 'devs']})
        mock_am.return_value = mod
        client = self._restricted_client()
        mock_gcm.return_value = client

        oidc_client.run_module()

        client.set_client_allowed_user_groups.assert_called_once_with(
            'uuid1', ['gid-admins', 'gid-devs']
        )
        assert res['exit']['changed'] is True

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_unchanged_groups_are_idempotent(self, mock_am, mock_gcm):
        mod, res = _make_module({'allowed_groups': ['maintainers', 'admins']})
        mock_am.return_value = mod
        client = self._restricted_client()
        mock_gcm.return_value = client

        oidc_client.run_module()

        client.set_client_allowed_user_groups.assert_not_called()
        assert res['exit']['changed'] is False

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_check_mode_reports_change_without_calling(self, mock_am, mock_gcm):
        mod, res = _make_module({'allowed_groups': ['devs']}, check_mode=True)
        mock_am.return_value = mod
        client = self._restricted_client()
        mock_gcm.return_value = client

        oidc_client.run_module()

        client.set_client_allowed_user_groups.assert_not_called()
        assert res['exit']['changed'] is True

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_unknown_group_fails_instead_of_silently_dropping(self, mock_am, mock_gcm):
        """Replacement semantics mean an unresolvable name cannot be skipped:
        doing so would quietly write a narrower allow list than asked for."""
        mod, res = _make_module({'allowed_groups': ['admins', 'nope']})
        mock_am.return_value = mod
        client = self._restricted_client()
        mock_gcm.return_value = client

        with pytest.raises(SystemExit):
            oidc_client.run_module()

        client.set_client_allowed_user_groups.assert_not_called()
        assert 'nope' in res['fail']['msg']


# ---------------------------------------------------------------------------
# callback_urls / logout_urls: unspecified must not blank existing URLs
# ---------------------------------------------------------------------------

class TestOIDCClientUrlPreservation:
    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_omitted_urls_are_preserved(self, mock_am, mock_gcm):
        mod, res = _make_module({'callback_urls': None, 'logout_urls': None})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = EXISTING_CLIENT

        oidc_client.run_module()

        client.update_oidc_client.assert_not_called()
        assert res['exit']['changed'] is False

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_explicit_empty_urls_still_clear(self, mock_am, mock_gcm):
        mod, res = _make_module({'callback_urls': [], 'logout_urls': []})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = EXISTING_CLIENT

        oidc_client.run_module()

        assert res['exit']['changed'] is True
        sent = client.update_oidc_client.call_args[0][1]
        assert sent['callbackURLs'] == []
        assert sent['logoutCallbackURLs'] == []

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_omitted_urls_on_create_default_to_empty(self, mock_am, mock_gcm):
        mod, res = _make_module({'callback_urls': None, 'logout_urls': None})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = None
        client.create_oidc_client.return_value = {**EXISTING_CLIENT}

        oidc_client.run_module()

        assert res['exit']['created'] is True
        sent = client.create_oidc_client.call_args[0][0]
        assert sent['callbackURLs'] == []
        assert sent['logoutCallbackURLs'] == []


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

class TestOIDCClientErrors:
    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_api_error_calls_fail_json(self, mock_am, mock_gcm):
        from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError

        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.side_effect = PocketIDError('500 Internal Server Error')

        with pytest.raises(SystemExit):
            oidc_client.run_module()

        assert '500' in res['fail']['msg']

    @patch.object(oidc_client, 'get_client_from_module')
    @patch.object(oidc_client, 'AnsibleModule')
    def test_create_non_400_error_raises(self, mock_am, mock_gcm):
        from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError

        mod, res = _make_module({})
        mock_am.return_value = mod
        client = MagicMock()
        mock_gcm.return_value = client
        client.get_oidc_client.return_value = None
        client.create_oidc_client.side_effect = PocketIDError('server error', status_code=500)

        with pytest.raises(SystemExit):
            oidc_client.run_module()

        assert 'server error' in res['fail']['msg']
