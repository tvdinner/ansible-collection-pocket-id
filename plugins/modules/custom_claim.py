#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: custom_claim
short_description: Manage custom OIDC claims in Pocket-ID
description:
    - Set custom OIDC claims on users or user groups in Pocket-ID.
    - Claims are included in OIDC tokens for the target user/group.
version_added: "1.0.0"
author:
    - Joe Stump (@joestump)
extends_documentation_fragment:
    - tvdinner.pocket_id.pocket_id
options:
    target_type:
        description:
            - Type of entity to set claims on.
        type: str
        required: true
        choices: ['user', 'user_group']
    target:
        description:
            - Username or group name to set claims on.
        type: str
        required: true
    claims:
        description:
            - List of custom claims to set.
            - Each claim must have a C(key) and C(value).
            - This is the definitive list; claims not in this list will be removed.
        type: list
        elements: dict
        required: true
        suboptions:
            key:
                description:
                    - Claim key/name.
                type: str
                required: true
            value:
                description:
                    - Claim value.
                type: str
                required: true
'''

EXAMPLES = r'''
- name: Set custom claims on a user
  tvdinner.pocket_id.custom_claim:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    target_type: user
    target: jsmith
    claims:
      - key: department
        value: engineering
      - key: employee_id
        value: "12345"

- name: Set custom claims on a group
  tvdinner.pocket_id.custom_claim:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    target_type: user_group
    target: admins
    claims:
      - key: role
        value: administrator
      - key: access_level
        value: full

- name: Clear all custom claims from a user
  tvdinner.pocket_id.custom_claim:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    target_type: user
    target: jsmith
    claims: []
'''

RETURN = r'''
claims:
    description: The custom claims after update.
    returned: always
    type: list
    elements: dict
    contains:
        key:
            description: Claim key.
            type: str
        value:
            description: Claim value.
            type: str
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.tvdinner.pocket_id.plugins.module_utils.common import (
    pocket_id_argument_spec,
    get_client_from_module,
)
from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDError


def normalize_claims(claims):
    """Normalize claims list for comparison."""
    if not claims:
        return []
    return sorted([{'key': c['key'], 'value': c['value']} for c in claims], key=lambda x: x['key'])


def claims_equal(existing, desired):
    """Check if two claim lists are equal."""
    return normalize_claims(existing) == normalize_claims(desired)


def run_module():
    argument_spec = pocket_id_argument_spec()
    argument_spec.update(
        target_type=dict(type='str', required=True, choices=['user', 'user_group']),
        target=dict(type='str', required=True),
        claims=dict(
            type='list',
            elements='dict',
            required=True,
            options=dict(
                key=dict(type='str', required=True),
                value=dict(type='str', required=True),
            ),
        ),
    )

    module = AnsibleModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
    )

    result = dict(
        changed=False,
        claims=[],
    )

    try:
        client = get_client_from_module(module)
        target_type = module.params['target_type']
        target = module.params['target']
        desired_claims = module.params['claims']

        # Find the target entity
        if target_type == 'user':
            entity = client.get_user(target)
            if not entity:
                module.fail_json(msg=f"User '{target}' not found", **result)
            existing_claims = client.get_user_custom_claims(entity['id'])
        else:  # user_group
            entity = client.get_user_group(target)
            if not entity:
                module.fail_json(msg=f"User group '{target}' not found", **result)
            existing_claims = client.get_group_custom_claims(entity['id'])

        # Check if update needed
        if not claims_equal(existing_claims, desired_claims):
            result['changed'] = True
            if not module.check_mode:
                # Format claims for API
                formatted_claims = [{'key': c['key'], 'value': c['value']} for c in desired_claims]

                if target_type == 'user':
                    result['claims'] = client.set_user_custom_claims(entity['id'], formatted_claims)
                else:
                    result['claims'] = client.set_group_custom_claims(entity['id'], formatted_claims)
            else:
                result['claims'] = desired_claims
        else:
            result['claims'] = existing_claims

        module.exit_json(**result)

    except PocketIDError as e:
        module.fail_json(msg=str(e), **result)


def main():
    run_module()


if __name__ == '__main__':
    main()
