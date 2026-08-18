# -*- coding: utf-8 -*-
# Copyright: (c) 2024-2026, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

from ansible_collections.tvdinner.core.plugins.module_utils.client import TVDinnerError as PocketIDError  # noqa: F401
from ansible_collections.tvdinner.core.plugins.module_utils.common import (
    client_from_module,
    connection_argument_spec,
)
def pocket_id_argument_spec():
    """Return the common connection argument spec for pocket_id modules."""
    return connection_argument_spec('pocket_id_url', 'pocket_id_api_key')


def get_client_from_module(module):
    """Create a PocketIDClient from module params."""
    from ansible_collections.tvdinner.pocket_id.plugins.module_utils.client import PocketIDClient
    return client_from_module(module, PocketIDClient, 'pocket_id_url', 'pocket_id_api_key')


def normalize_list(value):
    """
    Normalize a list for comparison.

    Sorts the list and removes duplicates.
    """
    if value is None:
        return []
    return sorted(set(value))


def normalize_oidc_client(client):
    """
    Normalize OIDC client data for comparison.

    Extracts and normalizes the fields we care about for idempotency checks.
    """
    if client is None:
        return None

    return {
        'clientId': client.get('clientId'),
        'name': client.get('name'),
        'callbackURLs': normalize_list(client.get('callbackURLs')),
        'logoutURLs': normalize_list(client.get('logoutURLs')),
        'isPublic': client.get('isPublic', False),
        'pkceEnabled': client.get('pkceEnabled', False),
    }


def normalize_user(user):
    """
    Normalize user data for comparison.
    """
    if user is None:
        return None

    return {
        'username': user.get('username'),
        'email': user.get('email'),
        'firstName': user.get('firstName'),
        'lastName': user.get('lastName'),
        'isAdmin': user.get('isAdmin', False),
        'disabled': user.get('disabled', False),
    }


def normalize_user_group(group):
    """
    Normalize user group data for comparison.
    """
    if group is None:
        return None

    return {
        'name': group.get('name'),
        'friendlyName': group.get('friendlyName'),
    }


def calculate_diff(before, after, module):
    """
    Calculate diff between two states for Ansible diff output.

    Args:
        before: State before change
        after: State after change
        module: AnsibleModule instance

    Returns:
        Dict with 'before' and 'after' keys for Ansible diff
    """
    if module._diff:
        return {
            'before': before,
            'after': after,
        }
    return {}


def lists_equal(list1, list2):
    """
    Compare two lists ignoring order.

    Args:
        list1: First list
        list2: Second list

    Returns:
        True if lists contain same elements
    """
    if list1 is None:
        list1 = []
    if list2 is None:
        list2 = []
    return set(list1) == set(list2)


def get_ids_from_names(items, name_field, names):
    """
    Get internal IDs from a list of items by name.

    Args:
        items: List of item dicts
        name_field: Field name containing the name (e.g., 'username', 'name')
        names: List of names to find

    Returns:
        List of internal IDs
    """
    name_to_id = {item.get(name_field): item.get('id') for item in items}
    return [name_to_id[name] for name in names if name in name_to_id]


def get_names_from_ids(items, name_field, ids):
    """
    Get names from a list of items by internal ID.

    Args:
        items: List of item dicts
        name_field: Field name containing the name
        ids: List of internal IDs to find

    Returns:
        List of names
    """
    id_to_name = {item.get('id'): item.get(name_field) for item in items}
    return [id_to_name[id] for id in ids if id in id_to_name]
