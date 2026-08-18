#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: user_info
short_description: Retrieve user information from Pocket-ID
description:
    - Retrieve information about users in Pocket-ID.
    - Can retrieve a single user by username or list all users.
version_added: "1.0.0"
author:
    - Joe Stump (@joestump)
extends_documentation_fragment:
    - tvdinner.pocket_id.pocket_id
options:
    username:
        description:
            - The username to retrieve information for.
            - If not specified, returns all users.
        type: str
'''

EXAMPLES = r'''
- name: Get information about a specific user
  tvdinner.pocket_id.user_info:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    username: jsmith
  register: user_info

- name: List all users
  tvdinner.pocket_id.user_info:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
  register: all_users
'''

RETURN = r'''
user:
    description: The user object when username is specified.
    returned: when username is specified and found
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
users:
    description: List of all users when username is not specified.
    returned: when username is not specified
    type: list
    elements: dict
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.tvdinner.pocket_id.plugins.module_utils.common import (
    pocket_id_argument_spec,
    get_client_from_module,
)
from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError


def run_module():
    argument_spec = pocket_id_argument_spec()
    argument_spec.update(
        username=dict(type='str'),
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
        username = module.params.get('username')

        if username:
            user = client.get_user(username)
            if user:
                # Get full user details including groups
                result['user'] = client.get_user_by_id(user['id'])
            else:
                module.fail_json(msg=f"User '{username}' not found", **result)
        else:
            result['users'] = client.list_users()

        module.exit_json(**result)

    except PocketIDError as e:
        module.fail_json(msg=str(e), **result)


def main():
    run_module()


if __name__ == '__main__':
    main()
