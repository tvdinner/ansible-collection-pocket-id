#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: user_group
short_description: Manage user groups in Pocket-ID
description:
    - Create, update, or delete user groups in Pocket-ID.
    - Can also manage group membership and allowed OIDC clients.
version_added: "1.0.0"
author:
    - Joe Stump (@joestump)
extends_documentation_fragment:
    - tvdinner.pocket_id.pocket_id
options:
    name:
        description:
            - Unique name for the group.
        type: str
        required: true
    state:
        description:
            - Whether the group should exist or not.
        type: str
        choices: ['present', 'absent']
        default: present
    friendly_name:
        description:
            - Human-readable display name for the group.
        type: str
    users:
        description:
            - List of usernames to include in this group.
            - This is the definitive list; users not in this list will be removed.
        type: list
        elements: str
    allowed_clients:
        description:
            - List of OIDC client_ids that this group can access.
            - This is the definitive list; clients not in this list will be removed.
        type: list
        elements: str
'''

EXAMPLES = r'''
- name: Create a basic group
  tvdinner.pocket_id.user_group:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    name: developers
    friendly_name: Development Team

- name: Create a group with members
  tvdinner.pocket_id.user_group:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    name: admins
    friendly_name: Administrators
    users:
      - admin
      - superuser

- name: Create a group with allowed clients
  tvdinner.pocket_id.user_group:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    name: app-users
    friendly_name: Application Users
    allowed_clients:
      - grafana
      - portainer

- name: Delete a group
  tvdinner.pocket_id.user_group:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    name: old-group
    state: absent
'''

RETURN = r'''
group:
    description: The user group object.
    returned: when state is present
    type: dict
    contains:
        id:
            description: Internal ID of the group.
            type: str
        name:
            description: Group name.
            type: str
        friendlyName:
            description: Human-readable display name.
            type: str
        users:
            description: List of users in the group.
            type: list
        allowedOidcClients:
            description: List of OIDC clients the group can access.
            type: list
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.tvdinner.pocket_id.plugins.module_utils.common import (
    pocket_id_argument_spec,
    get_client_from_module,
)
from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError


def build_group_data(module, existing=None):
    """Build group data dict from module params."""
    data = {
        'name': module.params['name'],
    }

    if module.params['friendly_name'] is not None:
        data['friendlyName'] = module.params['friendly_name']
    elif existing and existing.get('friendlyName'):
        data['friendlyName'] = existing['friendlyName']

    return data


def group_needs_update(existing, desired):
    """Check if group needs to be updated."""
    if desired.get('friendlyName') is not None and existing.get('friendlyName') != desired.get('friendlyName'):
        return True
    return False


def sync_group_users(client, group, desired_usernames, module):
    """Sync user membership for a group.

    Pocket ID replaces the whole membership in one call, so every desired
    username has to resolve to an ID; an unknown name is a playbook error
    rather than something to silently drop.
    """
    group_detail = client.get_user_group_by_id(group['id'])
    current_users = group_detail.get('users', [])
    current_usernames = set(u.get('username') for u in current_users)

    desired_usernames = set(desired_usernames or [])

    if current_usernames == desired_usernames:
        return False

    if module.check_mode:
        return True

    all_users = client.list_users()
    username_to_id = {u.get('username'): u.get('id') for u in all_users}

    missing = sorted(desired_usernames - set(username_to_id))
    if missing:
        module.fail_json(msg="Unknown user(s) in users: %s" % ', '.join(missing))

    client.set_group_users(
        group['id'],
        [username_to_id[name] for name in sorted(desired_usernames)],
    )
    return True


def sync_allowed_clients(client, group, desired_client_ids, module):
    """Sync allowed OIDC clients for a group.

    Pocket ID replaces the whole allow list in one call, so every desired
    client_id has to resolve to an internal ID; an unknown one is a playbook
    error rather than something to silently drop.
    """
    group_detail = client.get_user_group_by_id(group['id'])
    current_clients = group_detail.get('allowedOidcClients', [])
    current_client_ids = set(c.get('clientId') for c in current_clients)

    desired_client_ids = set(desired_client_ids or [])

    if current_client_ids == desired_client_ids:
        return False

    if module.check_mode:
        return True

    all_clients = client.list_oidc_clients()
    client_id_to_internal = {c.get('clientId'): c.get('id') for c in all_clients}

    missing = sorted(desired_client_ids - set(client_id_to_internal))
    if missing:
        module.fail_json(
            msg="Unknown client(s) in allowed_clients: %s" % ', '.join(missing)
        )

    client.set_group_allowed_oidc_clients(
        group['id'],
        [client_id_to_internal[cid] for cid in sorted(desired_client_ids)],
    )
    return True


def run_module():
    argument_spec = pocket_id_argument_spec()
    argument_spec.update(
        name=dict(type='str', required=True),
        state=dict(type='str', choices=['present', 'absent'], default='present'),
        friendly_name=dict(type='str'),
        users=dict(type='list', elements='str'),
        allowed_clients=dict(type='list', elements='str'),
    )

    module = AnsibleModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
    )

    result = dict(
        changed=False,
    )

    try:
        client = get_client_from_module(module)
        name = module.params['name']
        state = module.params['state']

        existing = client.get_user_group(name)

        if state == 'absent':
            if existing:
                result['changed'] = True
                if not module.check_mode:
                    client.delete_user_group(existing['id'])
        else:
            desired = build_group_data(module, existing)

            if existing:
                # Update existing group
                if group_needs_update(existing, desired):
                    result['changed'] = True
                    if not module.check_mode:
                        updated = client.update_user_group(existing['id'], desired)
                        result['group'] = updated
                    else:
                        result['group'] = existing
                else:
                    result['group'] = existing

                # Sync user membership if users param is provided
                if module.params['users'] is not None:
                    users_changed = sync_group_users(
                        client, existing, module.params['users'], module
                    )
                    if users_changed:
                        result['changed'] = True

                # Sync allowed clients if param is provided
                if module.params['allowed_clients'] is not None:
                    clients_changed = sync_allowed_clients(
                        client, existing, module.params['allowed_clients'], module
                    )
                    if clients_changed:
                        result['changed'] = True

                # Refresh group data if anything changed
                if result['changed'] and not module.check_mode:
                    result['group'] = client.get_user_group_by_id(existing['id'])

            else:
                # Create new group
                result['changed'] = True
                if not module.check_mode:
                    created = client.create_user_group(desired)
                    result['group'] = created

                    # Sync user membership for new group
                    if module.params['users']:
                        sync_group_users(
                            client, created, module.params['users'], module
                        )

                    # Sync allowed clients for new group
                    if module.params['allowed_clients']:
                        sync_allowed_clients(
                            client, created, module.params['allowed_clients'], module
                        )

                    # Refresh group data
                    result['group'] = client.get_user_group_by_id(created['id'])

        module.exit_json(**result)

    except PocketIDError as e:
        module.fail_json(msg=str(e), **result)


def main():
    run_module()


if __name__ == '__main__':
    main()
