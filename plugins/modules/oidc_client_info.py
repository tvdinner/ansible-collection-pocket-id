#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: oidc_client_info
short_description: Retrieve OIDC client information from Pocket-ID
description:
    - Retrieve information about OIDC clients in Pocket-ID.
    - Can retrieve a single client by client_id or list all clients.
version_added: "1.0.0"
author:
    - Joe Stump (@joestump)
extends_documentation_fragment:
    - tvdinner.pocket_id.pocket_id
options:
    client_id:
        description:
            - The client_id to retrieve information for.
            - If not specified, returns all clients.
        type: str
'''

EXAMPLES = r'''
- name: Get information about a specific client
  tvdinner.pocket_id.oidc_client_info:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
    client_id: my-app
  register: client_info

- name: List all OIDC clients
  tvdinner.pocket_id.oidc_client_info:
    pocket_id_url: https://identity.example.com
    pocket_id_api_key: "{{ pocket_id_api_key }}"
  register: all_clients
'''

RETURN = r'''
client:
    description: The OIDC client object when client_id is specified.
    returned: when client_id is specified and found
    type: dict
    contains:
        id:
            description: Internal ID of the client.
            type: str
        clientId:
            description: The client_id used in OAuth flows.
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
clients:
    description: List of all OIDC clients when client_id is not specified.
    returned: when client_id is not specified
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
        client_id=dict(type='str'),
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
        client_id = module.params.get('client_id')

        if client_id:
            oidc_client = client.get_oidc_client(client_id)
            if oidc_client:
                result['client'] = oidc_client
            else:
                module.fail_json(msg=f"OIDC client '{client_id}' not found", **result)
        else:
            result['clients'] = client.list_oidc_clients()

        module.exit_json(**result)

    except PocketIDError as e:
        module.fail_json(msg=str(e), **result)


def main():
    run_module()


if __name__ == '__main__':
    main()
