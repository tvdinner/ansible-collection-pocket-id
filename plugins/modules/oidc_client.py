#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: oidc_client
short_description: Manage OIDC clients in Pocket-ID
description:
    - Create, update, or delete OIDC clients in Pocket-ID.
    - Supports all OIDC client configuration options.
version_added: "1.0.0"
author:
    - Joe Stump (@joestump)
extends_documentation_fragment:
    - tvdinner.pocket_id.pocket_id
options:
    client_id:
        description:
            - Unique identifier for the OIDC client.
            - This is the client_id used in OAuth flows.
        type: str
        required: true
    name:
        description:
            - Display name for the OIDC client.
            - If not specified, defaults to client_id.
        type: str
    state:
        description:
            - Whether the client should exist or not.
        type: str
        choices: ['present', 'absent']
        default: present
    callback_urls:
        description:
            - List of allowed redirect URIs for the client.
            - If omitted, the client's existing redirect URIs are left unchanged.
        type: list
        elements: str
    logout_urls:
        description:
            - List of allowed post-logout redirect URIs.
            - If omitted, the client's existing post-logout URIs are left unchanged.
        type: list
        elements: str
    is_public:
        description:
            - Whether this is a public client (no client secret).
            - Use for native apps or SPAs.
        type: bool
        default: false
    pkce_enabled:
        description:
            - Whether PKCE is required for this client.
        type: bool
        default: false
    allowed_groups:
        description:
            - List of group names that are allowed to use this client.
            - This is the definitive list; groups not in this list will be removed.
            - If omitted, the client's group restriction is left completely unchanged.
            - Setting this to an explicit empty list clears the restriction and
              makes the client accessible to every user.
            - All names given must already exist, otherwise the module fails.
        type: list
        elements: str
    regenerate_secret:
        description:
            - Force regeneration of client secret.
            - Only applies to non-public clients.
        type: bool
        default: false
    launch_url:
        description:
            - Client Launch URL shown in the Pocket ID UI (maps to C(launchURL) in the API).
            - Should deep-link to the OIDC initiation flow when possible.
            - If omitted, an existing client's launch URL is left unchanged rather
              than cleared, matching the behaviour of I(callback_urls). Pass an
              empty string to clear it.
        type: str
        required: false
    logo_url:
        description:
            - URL of the service logo image to download and upload to Pocket ID.
            - The image is downloaded from this URL and uploaded as the client logo via the
              Pocket ID logo endpoint.
            - Recommended source is the selfhst icons CDN, e.g.
              C(https://cdn.jsdelivr.net/gh/selfhst/icons@main/png/<service>.png).
            - Logo is only uploaded when the client has no logo (C(hasLogo) is false).
              Use I(force_logo_update) to override.
            - Ignored in check mode.
        type: str
        required: false
    force_logo_update:
        description:
            - Force re-upload of the logo even if one is already set.
        type: bool
        default: false
'''

EXAMPLES = r'''
- name: Create a basic OIDC client
  tvdinner.pocket_id.oidc_client:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    client_id: my-app
    name: My Application
    callback_urls:
      - https://myapp.example.com/callback
  register: client

- name: Create a client with PKCE
  tvdinner.pocket_id.oidc_client:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    client_id: spa-app
    name: Single Page App
    is_public: true
    pkce_enabled: true
    callback_urls:
      - https://spa.example.com/callback

- name: Create client restricted to specific groups
  tvdinner.pocket_id.oidc_client:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    client_id: admin-app
    name: Admin Application
    callback_urls:
      - https://admin.example.com/callback
    allowed_groups:
      - admins
      - superusers

- name: Delete an OIDC client
  tvdinner.pocket_id.oidc_client:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    client_id: old-app
    state: absent
'''

RETURN = r'''
client:
    description: The OIDC client object.
    returned: when state is present
    type: dict
    contains:
        id:
            description: Internal ID of the client.
            type: str
        clientId:
            description: The client_id used in OAuth flows.
            type: str
        clientSecret:
            description: The client secret (only returned on create or regenerate).
            type: str
        name:
            description: Display name of the client.
            type: str
        callbackURLs:
            description: List of allowed redirect URIs.
            type: list
        logoutURLs:
            description: List of allowed post-logout redirect URIs.
            type: list
        isPublic:
            description: Whether this is a public client.
            type: bool
        pkceEnabled:
            description: Whether PKCE is required.
            type: bool
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.tvdinner.pocket_id.plugins.module_utils.common import (
    pocket_id_argument_spec,
    get_client_from_module,
    lists_equal,
)
from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError


def build_client_data(module, existing=None):
    """Build client data dict from module params.

    An unspecified URL list means "leave alone", not "empty" — carry the
    existing value forward so omitting the parameter cannot silently strip a
    client's callback or logout URLs.
    """
    callback_urls = module.params['callback_urls']
    if callback_urls is None:
        callback_urls = list(existing.get('callbackURLs') or []) if existing else []

    logout_urls = module.params['logout_urls']
    if logout_urls is None:
        logout_urls = list(existing.get('logoutCallbackURLs') or []) if existing else []

    data = {
        'id': module.params['client_id'],
        'name': module.params['name'] or module.params['client_id'],
        'callbackURLs': callback_urls,
        'logoutCallbackURLs': logout_urls,
        'isPublic': module.params['is_public'],
        'pkceEnabled': module.params['pkce_enabled'],
    }
    if module.params.get('launch_url') is not None:
        # An explicit empty string clears the launch URL.
        data['launchURL'] = module.params['launch_url']
    elif existing and existing.get('launchURL'):
        # Same rule as the URL lists above: unspecified means "leave alone",
        # not "clear". Without this, every call site that omits launch_url
        # reported changed on each run and PUT a payload carrying no launchURL,
        # silently wiping a launch URL set anywhere else.
        data['launchURL'] = existing['launchURL']
    return data


def client_needs_update(existing, desired):
    """Check if client needs to be updated."""
    if existing.get('name') != desired.get('name'):
        return True
    if not lists_equal(existing.get('callbackURLs'), desired.get('callbackURLs')):
        return True
    if not lists_equal(existing.get('logoutCallbackURLs'), desired.get('logoutCallbackURLs')):
        return True
    if existing.get('isPublic') != desired.get('isPublic'):
        return True
    if existing.get('pkceEnabled') != desired.get('pkceEnabled'):
        return True
    if existing.get('launchURL') != desired.get('launchURL'):
        return True
    return False


def sync_allowed_groups(client, existing_client, allowed_group_names, module):
    """Sync allowed groups for a client.

    Only ever called when the caller explicitly specified allowed_groups —
    an unspecified parameter must leave the client's group restriction alone.
    Pocket ID replaces the whole allow list in one call, so every desired
    group name has to resolve to an ID; a name that does not exist is a
    playbook error rather than something to silently drop.
    """
    current_allowed = existing_client.get('allowedUserGroups', [])
    current_group_names = set(g.get('name') for g in current_allowed)
    desired_group_names = set(allowed_group_names or [])

    if current_group_names == desired_group_names:
        return False

    if module.check_mode:
        return True

    all_groups = client.list_user_groups()
    name_to_id = {g.get('name'): g.get('id') for g in all_groups}

    missing = sorted(desired_group_names - set(name_to_id))
    if missing:
        module.fail_json(
            msg="Unknown group(s) in allowed_groups: %s" % ', '.join(missing)
        )

    client.set_client_allowed_user_groups(
        existing_client['id'],
        [name_to_id[name] for name in sorted(desired_group_names)],
    )
    return True


def run_module():
    argument_spec = pocket_id_argument_spec()
    argument_spec.update(
        client_id=dict(type='str', required=True),
        name=dict(type='str'),
        state=dict(type='str', choices=['present', 'absent'], default='present'),
        callback_urls=dict(type='list', elements='str'),
        logout_urls=dict(type='list', elements='str'),
        is_public=dict(type='bool', default=False),
        pkce_enabled=dict(type='bool', default=False),
        allowed_groups=dict(type='list', elements='str'),
        regenerate_secret=dict(type='bool', default=False),
        launch_url=dict(type='str'),
        logo_url=dict(type='str'),
        force_logo_update=dict(type='bool', default=False),
    )

    module = AnsibleModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
    )

    result = dict(
        changed=False,
        created=False,
    )

    try:
        client = get_client_from_module(module)
        client_id = module.params['client_id']
        state = module.params['state']

        existing = client.get_oidc_client(client_id)

        if state == 'absent':
            if existing:
                result['changed'] = True
                if not module.check_mode:
                    client.delete_oidc_client(existing['id'])
        else:
            desired = build_client_data(module, existing)

            if existing:
                # Update existing client
                if client_needs_update(existing, desired):
                    result['changed'] = True
                    if not module.check_mode:
                        updated = client.update_oidc_client(existing['id'], desired)
                        result['client'] = updated
                    else:
                        result['client'] = existing
                else:
                    result['client'] = existing

                # Handle secret regeneration
                if module.params['regenerate_secret'] and not module.params['is_public']:
                    result['changed'] = True
                    if not module.check_mode:
                        secret_response = client.create_oidc_client_secret(existing['id'])
                        if 'client' in result:
                            result['client']['clientSecret'] = secret_response.get('secret', '')
                        else:
                            result['client'] = client.get_oidc_client_by_id(existing['id'])
                            result['client']['clientSecret'] = secret_response.get('secret', '')

                # Sync allowed groups only when the caller asked for a specific
                # set. Omitting the parameter must not be read as "no groups",
                # which would strip the restriction off a gated client.
                if module.params['allowed_groups'] is not None:
                    groups_changed = sync_allowed_groups(
                        client, existing, module.params['allowed_groups'], module
                    )
                    if groups_changed:
                        result['changed'] = True
                        if not module.check_mode and 'client' in result:
                            result['client'] = client.get_oidc_client_by_id(existing['id'])

                # Upload logo if requested and not already set
                logo_url = module.params.get('logo_url')
                if logo_url and not module.check_mode and 'client' in result:
                    has_logo = result['client'].get('hasLogo', False)
                    if not has_logo or module.params.get('force_logo_update'):
                        client.upload_client_logo(result['client']['id'], logo_url)
                        result['changed'] = True

            else:
                # Create new client
                result['changed'] = True
                result['created'] = True
                if not module.check_mode:
                    try:
                        created = client.create_oidc_client(desired)
                        result['client'] = created

                        # Sync allowed groups for new client
                        if module.params['allowed_groups']:
                            sync_allowed_groups(
                                client, created, module.params['allowed_groups'], module
                            )
                            result['client'] = client.get_oidc_client_by_id(created['id'])
                    except PocketIDError as create_err:
                        if create_err.status_code == 400:
                            # 400 means the client already exists but wasn't found via list
                            # (e.g. Pocket ID pagination bug). Treat as already-present.
                            result['changed'] = False
                            result['created'] = False
                            result['client'] = {'id': client_id}
                        else:
                            raise

                    # Upload logo on new client creation
                    logo_url = module.params.get('logo_url')
                    if logo_url and result.get('created') and 'client' in result:
                        client.upload_client_logo(result['client']['id'], logo_url)

        module.exit_json(**result)

    except PocketIDError as e:
        module.fail_json(msg=str(e), **result)


def main():
    run_module()


if __name__ == '__main__':
    main()
