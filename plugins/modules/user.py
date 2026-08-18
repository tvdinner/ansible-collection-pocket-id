#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: user
short_description: Manage users in Pocket-ID
description:
    - Create, update, or delete users in Pocket-ID.
    - Can also manage group membership.
version_added: "1.0.0"
author:
    - Joe Stump (@joestump)
extends_documentation_fragment:
    - tvdinner.pocket_id.pocket_id
options:
    username:
        description:
            - Unique username for the user.
        type: str
        required: true
    state:
        description:
            - Whether the user should exist or not.
        type: str
        choices: ['present', 'absent']
        default: present
    email:
        description:
            - Email address for the user.
        type: str
    first_name:
        description:
            - First name of the user.
        type: str
    last_name:
        description:
            - Last name of the user.
        type: str
    is_admin:
        description:
            - Whether the user has admin privileges.
        type: bool
        default: false
    disabled:
        description:
            - Whether the user account is disabled.
        type: bool
        default: false
    groups:
        description:
            - List of group names to assign the user to.
            - This is the definitive list; user will be removed from groups not in this list.
        type: list
        elements: str
'''

EXAMPLES = r'''
- name: Create a user
  tvdinner.pocket_id.user:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    username: jsmith
    email: jsmith@example.com
    first_name: John
    last_name: Smith

- name: Create an admin user
  tvdinner.pocket_id.user:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    username: admin
    email: admin@example.com
    first_name: Admin
    last_name: User
    is_admin: true

- name: Create a user with group membership
  tvdinner.pocket_id.user:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    username: developer
    email: dev@example.com
    first_name: Dev
    last_name: User
    groups:
      - developers
      - users

- name: Disable a user
  tvdinner.pocket_id.user:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    username: jsmith
    disabled: true

- name: Delete a user
  tvdinner.pocket_id.user:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    username: old-user
    state: absent
'''

RETURN = r'''
user:
    description: The user object.
    returned: when state is present
    type: dict
    contains:
        id:
            description: Internal ID of the user.
            type: str
        username:
            description: Username.
            type: str
        email:
            description: Email address.
            type: str
        firstName:
            description: First name.
            type: str
        lastName:
            description: Last name.
            type: str
        isAdmin:
            description: Whether user is an admin.
            type: bool
        disabled:
            description: Whether user is disabled.
            type: bool
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.tvdinner.pocket_id.plugins.module_utils.common import (
    pocket_id_argument_spec,
    get_client_from_module,
)
from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError


def build_user_data(module, existing=None):
    """Build user data dict from module params."""
    data = {
        'username': module.params['username'],
    }

    # Only include optional fields if provided
    if module.params['email'] is not None:
        data['email'] = module.params['email']
    elif existing and existing.get('email'):
        data['email'] = existing['email']

    if module.params['first_name'] is not None:
        data['firstName'] = module.params['first_name']
    elif existing and existing.get('firstName'):
        data['firstName'] = existing['firstName']

    if module.params['last_name'] is not None:
        data['lastName'] = module.params['last_name']
    elif existing and existing.get('lastName'):
        data['lastName'] = existing['lastName']

    data['isAdmin'] = module.params['is_admin']
    data['disabled'] = module.params['disabled']

    return data


def user_needs_update(existing, desired):
    """Check if user needs to be updated."""
    fields_to_check = ['email', 'firstName', 'lastName', 'isAdmin', 'disabled']
    for field in fields_to_check:
        if desired.get(field) is not None and existing.get(field) != desired.get(field):
            return True
    return False


def sync_user_groups(client, user, desired_group_names, module):
    """Sync group membership for a user.

    Pocket ID replaces the whole membership in one call, so every desired
    group name has to resolve to an ID; an unknown name is a playbook error
    rather than something to silently drop.
    """
    user_detail = client.get_user_by_id(user['id'])
    current_groups = user_detail.get('userGroups', [])
    current_group_names = set(g.get('name') for g in current_groups)

    desired_group_names = set(desired_group_names or [])

    if current_group_names == desired_group_names:
        return False

    if module.check_mode:
        return True

    all_groups = client.list_user_groups()
    name_to_id = {g.get('name'): g.get('id') for g in all_groups}

    missing = sorted(desired_group_names - set(name_to_id))
    if missing:
        module.fail_json(msg="Unknown group(s) in groups: %s" % ', '.join(missing))

    client.set_user_groups(
        user['id'],
        [name_to_id[name] for name in sorted(desired_group_names)],
    )
    return True


def run_module():
    argument_spec = pocket_id_argument_spec()
    argument_spec.update(
        username=dict(type='str', required=True),
        state=dict(type='str', choices=['present', 'absent'], default='present'),
        email=dict(type='str'),
        first_name=dict(type='str'),
        last_name=dict(type='str'),
        is_admin=dict(type='bool', default=False),
        disabled=dict(type='bool', default=False),
        groups=dict(type='list', elements='str'),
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
        username = module.params['username']
        state = module.params['state']

        existing = client.get_user(username)

        if state == 'absent':
            if existing:
                result['changed'] = True
                if not module.check_mode:
                    client.delete_user(existing['id'])
        else:
            desired = build_user_data(module, existing)

            if existing:
                # Update existing user
                if user_needs_update(existing, desired):
                    result['changed'] = True
                    if not module.check_mode:
                        updated = client.update_user(existing['id'], desired)
                        result['user'] = updated
                    else:
                        result['user'] = existing
                else:
                    result['user'] = existing

                # Sync group membership if groups param is provided
                if module.params['groups'] is not None:
                    groups_changed = sync_user_groups(
                        client, existing, module.params['groups'], module
                    )
                    if groups_changed:
                        result['changed'] = True
                        if not module.check_mode:
                            result['user'] = client.get_user_by_id(existing['id'])

            else:
                # Create new user
                result['changed'] = True
                if not module.check_mode:
                    created = client.create_user(desired)
                    result['user'] = created

                    # Sync group membership for new user
                    if module.params['groups']:
                        sync_user_groups(
                            client, created, module.params['groups'], module
                        )
                        result['user'] = client.get_user_by_id(created['id'])

        module.exit_json(**result)

    except PocketIDError as e:
        module.fail_json(msg=str(e), **result)


def main():
    run_module()


if __name__ == '__main__':
    main()
