#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: user_group_info
short_description: Retrieve user group information from Pocket-ID
description:
    - Retrieve information about user groups in Pocket-ID.
    - Can retrieve a single group by name or list all groups.
version_added: "1.0.0"
author:
    - Joe Stump (@joestump)
extends_documentation_fragment:
    - tvdinner.pocket_id.pocket_id
options:
    name:
        description:
            - The group name to retrieve information for.
            - If not specified, returns all groups.
        type: str
'''

EXAMPLES = r'''
- name: Get information about a specific group
  tvdinner.pocket_id.user_group_info:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    name: developers
  register: group_info

- name: List all groups
  tvdinner.pocket_id.user_group_info:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
  register: all_groups
'''

RETURN = r'''
group:
    description: The user group object when name is specified.
    returned: when name is specified and found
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
groups:
    description: List of all groups when name is not specified.
    returned: when name is not specified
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
        name=dict(type='str'),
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
        name = module.params.get('name')

        if name:
            group = client.get_user_group(name)
            if group:
                # Get full group details including users and allowed clients
                result['group'] = client.get_user_group_by_id(group['id'])
            else:
                module.fail_json(msg=f"User group '{name}' not found", **result)
        else:
            result['groups'] = client.list_user_groups()

        module.exit_json(**result)

    except PocketIDError as e:
        module.fail_json(msg=str(e), **result)


def main():
    run_module()


if __name__ == '__main__':
    main()
