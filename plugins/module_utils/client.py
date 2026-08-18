# -*- coding: utf-8 -*-
# Copyright: (c) 2024-2026, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import json

from ansible.module_utils.common.text.converters import to_native
from ansible.module_utils.six.moves.urllib.error import HTTPError
from ansible.module_utils.urls import Request

from ansible_collections.tvdinner.core.plugins.module_utils.client import (
    AUTH_HEADER, RESTClient,
    TVDinnerError as PocketIDError,
)


class PocketIDClient(RESTClient):
    """pocket_id API client built on the shared tvdinner.core RESTClient.

    Auth, JSON handling, timeouts, TLS verification and error mapping are
    inherited; this class only carries the product endpoints.
    """

    def __init__(self, url, token, **kwargs):
        super(PocketIDClient, self).__init__(
            url, token, auth_style=AUTH_HEADER, auth_header_name='X-API-KEY', **kwargs)

    # ========== OIDC Client Methods ==========

    def list_oidc_clients(self):
        """List all OIDC clients, paginating through all pages."""
        page = 1
        all_clients = []
        while True:
            response = self.request('GET', '/api/oidc/clients', params={'page': page, 'limit': 100})
            if isinstance(response, dict) and 'data' in response:
                all_clients.extend(response['data'])
                pagination = response.get('pagination', {})
                if page >= pagination.get('totalPages', 1):
                    break
                page += 1
            else:
                return response if not all_clients else all_clients
        return all_clients

    def get_oidc_client(self, client_id):
        """
        Get a specific OIDC client by client_id.

        First tries a direct GET by ID (fast path), then falls back to
        searching the paginated list.

        Args:
            client_id: The client_id of the OIDC client (OAuth clientId, not internal UUID)

        Returns:
            OIDC client object or None if not found
        """
        # Fast path: try direct GET by ID
        try:
            return self.request('GET', f'/api/oidc/clients/{client_id}')
        except PocketIDError as e:
            if e.status_code == 404:
                pass  # Client not found, fall through to list search
            else:
                raise

        # Fallback: search paginated list
        clients = self.list_oidc_clients()
        for client in clients:
            if client.get('id') == client_id:
                return client
        return None

    def get_oidc_client_by_id(self, id):
        """
        Get a specific OIDC client by internal ID.

        Args:
            id: Internal ID of the OIDC client

        Returns:
            OIDC client object
        """
        return self.request('GET', f'/api/oidc/clients/{id}')

    def create_oidc_client(self, client_data):
        """
        Create a new OIDC client.

        Args:
            client_data: Dict with client configuration

        Returns:
            Created OIDC client object
        """
        created = self.request('POST', '/api/oidc/clients', data=client_data)
        # v2 API requires separate secret generation
        if created and not created.get('credentials'):
            secret_response = self.create_oidc_client_secret(created['id'])
            created['clientSecret'] = secret_response.get('secret', '')
        return created

    def update_oidc_client(self, id, client_data):
        """
        Update an existing OIDC client.

        Args:
            id: Internal ID of the OIDC client
            client_data: Dict with updated configuration

        Returns:
            Updated OIDC client object
        """
        return self.request('PUT', f'/api/oidc/clients/{id}', data=client_data)

    def delete_oidc_client(self, id):
        """
        Delete an OIDC client.

        Args:
            id: Internal ID of the OIDC client
        """
        return self.request('DELETE', f'/api/oidc/clients/{id}')

    def create_oidc_client_secret(self, id):
        """
        Generate a new client secret.

        Args:
            id: Internal ID of the OIDC client

        Returns:
            Dict with 'secret' key containing the new client secret
        """
        return self.request('POST', f'/api/oidc/clients/{id}/secret')

    def upload_client_logo(self, internal_id, logo_url):
        """
        Download an image from logo_url and upload it to Pocket ID as the client logo.

        Args:
            internal_id: Internal ID of the OIDC client (UUID)
            logo_url: URL of the image to download and upload

        Raises:
            PocketIDError: If download or upload fails
        """
        import uuid as _uuid

        # Download the image from the source URL
        downloader = Request(use_netrc=False)
        try:
            dl_response = downloader.open(
                method='GET',
                url=logo_url,
                validate_certs=self.validate_certs,
                timeout=self.timeout,
            )
            image_data = dl_response.read()
        except Exception as e:
            raise PocketIDError("Failed to download logo from {}: {}".format(logo_url, str(e)))

        # Determine MIME type and filename from URL extension
        url_path = logo_url.lower().split('?')[0]
        if url_path.endswith('.svg'):
            mime_type = 'image/svg+xml'
            filename = 'logo.svg'
        elif url_path.endswith('.jpg') or url_path.endswith('.jpeg'):
            mime_type = 'image/jpeg'
            filename = 'logo.jpg'
        elif url_path.endswith('.webp'):
            mime_type = 'image/webp'
            filename = 'logo.webp'
        else:
            mime_type = 'image/png'
            filename = 'logo.png'

        # Build multipart/form-data body
        boundary = _uuid.uuid4().hex
        crlf = b'\r\n'
        body = (
            ('--' + boundary).encode('utf-8') + crlf +
            ('Content-Disposition: form-data; name="file"; filename="' + filename + '"').encode('utf-8') + crlf +
            ('Content-Type: ' + mime_type).encode('utf-8') + crlf +
            crlf +
            image_data +
            crlf +
            ('--' + boundary + '--').encode('utf-8') + crlf
        )

        upload_url = '{}/api/oidc/clients/{}/logo'.format(self.base_url, internal_id)
        headers = dict(self._auth_headers())
        headers['Content-Type'] = 'multipart/form-data; boundary=' + boundary

        try:
            self._request.open(
                method='POST',
                url=upload_url,
                data=body,
                headers=headers,
                validate_certs=self.validate_certs,
                timeout=self.timeout,
            )
        except HTTPError as e:
            content = e.read()
            try:
                error_data = json.loads(content) if content else {}
                message = error_data.get('message', str(e))
            except (ValueError, TypeError):
                message = to_native(content, errors='surrogate_or_replace') if content else str(e)
            raise PocketIDError(
                "Failed to upload logo: {}".format(message),
                status_code=e.code,
            )

    # ========== User Methods ==========

    def list_users(self):
        """List all users."""
        response = self.request('GET', '/api/users')
        if isinstance(response, dict) and 'data' in response:
            return response['data']
        return response

    def get_user(self, username):
        """
        Get a specific user by username.

        Args:
            username: Username to find

        Returns:
            User object or None if not found
        """
        users = self.list_users()
        for user in users:
            if user.get('username') == username:
                return user
        return None

    def get_user_by_id(self, id):
        """
        Get a specific user by internal ID.

        Args:
            id: Internal ID of the user

        Returns:
            User object
        """
        return self.request('GET', f'/api/users/{id}')

    def create_user(self, user_data):
        """
        Create a new user.

        Args:
            user_data: Dict with user configuration

        Returns:
            Created user object
        """
        return self.request('POST', '/api/users', data=user_data)

    def update_user(self, id, user_data):
        """
        Update an existing user.

        Args:
            id: Internal ID of the user
            user_data: Dict with updated configuration

        Returns:
            Updated user object
        """
        return self.request('PUT', f'/api/users/{id}', data=user_data)

    def delete_user(self, id):
        """
        Delete a user.

        Args:
            id: Internal ID of the user
        """
        return self.request('DELETE', f'/api/users/{id}')

    # ========== User Group Methods ==========

    def list_user_groups(self):
        """List all user groups."""
        response = self.request('GET', '/api/user-groups')
        if isinstance(response, dict) and 'data' in response:
            return response['data']
        return response

    def get_user_group(self, name):
        """
        Get a specific group by name.

        Args:
            name: Group name to find

        Returns:
            Group object or None if not found
        """
        groups = self.list_user_groups()
        for group in groups:
            if group.get('name') == name:
                return group
        return None

    def get_user_group_by_id(self, id):
        """
        Get a specific group by internal ID.

        Args:
            id: Internal ID of the group

        Returns:
            Group object
        """
        return self.request('GET', f'/api/user-groups/{id}')

    def create_user_group(self, group_data):
        """
        Create a new user group.

        Args:
            group_data: Dict with group configuration

        Returns:
            Created group object
        """
        return self.request('POST', '/api/user-groups', data=group_data)

    def update_user_group(self, id, group_data):
        """
        Update an existing user group.

        Args:
            id: Internal ID of the group
            group_data: Dict with updated configuration

        Returns:
            Updated group object
        """
        return self.request('PUT', f'/api/user-groups/{id}', data=group_data)

    def delete_user_group(self, id):
        """
        Delete a user group.

        Args:
            id: Internal ID of the group
        """
        return self.request('DELETE', f'/api/user-groups/{id}')

    def set_group_users(self, group_id, user_ids):
        """
        Replace the full set of users in a group.

        Pocket ID v2 exposes no per-user add/remove route; membership is set
        wholesale via PUT /api/user-groups/{id}/users. Callers must pass the
        complete desired membership, not a delta.

        Args:
            group_id: Internal ID of the group
            user_ids: Complete list of internal user IDs the group should contain

        Returns:
            Updated group object
        """
        return self.request(
            'PUT',
            f'/api/user-groups/{group_id}/users',
            data={'userIds': list(user_ids)},
        )

    def set_user_groups(self, user_id, group_ids):
        """
        Replace the full set of groups a user belongs to.

        Pocket ID v2 exposes no per-group add/remove route; membership is set
        wholesale via PUT /api/users/{id}/user-groups. Callers must pass the
        complete desired membership, not a delta.

        Args:
            user_id: Internal ID of the user
            group_ids: Complete list of internal group IDs the user should belong to

        Returns:
            Updated user object
        """
        return self.request(
            'PUT',
            f'/api/users/{user_id}/user-groups',
            data={'userGroupIds': list(group_ids)},
        )

    # ========== Custom Claims Methods ==========

    def get_user_custom_claims(self, user_id):
        """
        Get custom claims for a user.

        Pocket ID v2 returns customClaims inline with the user object via
        GET /api/users/{id}. There is no separate custom-claims sub-endpoint.

        Args:
            user_id: Internal ID of the user

        Returns:
            List of custom claims
        """
        user = self.request('GET', f'/api/users/{user_id}')
        return user.get('customClaims', [])

    def set_user_custom_claims(self, user_id, claims):
        """
        Set custom claims for a user.

        Pocket ID v2 uses PUT /api/custom-claims/user/{userId}.

        Args:
            user_id: Internal ID of the user
            claims: List of claim dicts with 'key' and 'value'

        Returns:
            Updated claims
        """
        return self.request('PUT', f'/api/custom-claims/user/{user_id}', data=claims)

    def get_group_custom_claims(self, group_id):
        """
        Get custom claims for a group.

        Pocket ID v2 returns customClaims inline with the group object via
        GET /api/user-groups/{id}. There is no separate custom-claims sub-endpoint.

        Args:
            group_id: Internal ID of the group

        Returns:
            List of custom claims
        """
        group = self.request('GET', f'/api/user-groups/{group_id}')
        return group.get('customClaims', [])

    def set_group_custom_claims(self, group_id, claims):
        """
        Set custom claims for a group.

        Pocket ID v2 uses PUT /api/custom-claims/user-group/{userGroupId}.

        Args:
            group_id: Internal ID of the group
            claims: List of claim dicts with 'key' and 'value'

        Returns:
            Updated claims
        """
        return self.request('PUT', f'/api/custom-claims/user-group/{group_id}', data=claims)

    # ========== Allowed Clients for Groups ==========

    def get_group_allowed_clients(self, group_id):
        """
        Get allowed OIDC clients for a group.

        Args:
            group_id: Internal ID of the group

        Returns:
            List of allowed client objects
        """
        group = self.get_user_group_by_id(group_id)
        return group.get('allowedOidcClients', [])

    def set_group_allowed_oidc_clients(self, group_id, client_ids):
        """
        Replace the full set of OIDC clients a group is allowed to access.

        Pocket ID v2 exposes no per-client add/remove route; the allow list is
        set wholesale via PUT /api/user-groups/{id}/allowed-oidc-clients.
        Callers must pass the complete desired list, not a delta.

        Args:
            group_id: Internal ID of the group
            client_ids: Complete list of internal OIDC client IDs to allow

        Returns:
            Updated group object
        """
        return self.request(
            'PUT',
            f'/api/user-groups/{group_id}/allowed-oidc-clients',
            data={'oidcClientIds': list(client_ids)},
        )

    def set_client_allowed_user_groups(self, client_id, group_ids):
        """
        Replace the full set of user groups allowed to use an OIDC client.

        Pocket ID v2 exposes no per-group add/remove route; the allow list is
        set wholesale via PUT /api/oidc/clients/{id}/allowed-user-groups.
        Callers must pass the complete desired list, not a delta.

        Passing an empty list clears the restriction, making the client
        accessible to every user — callers must not do so merely because the
        caller left the parameter unspecified.

        Args:
            client_id: Internal ID of the OIDC client
            group_ids: Complete list of internal user group IDs to allow

        Returns:
            Updated OIDC client object
        """
        return self.request(
            'PUT',
            f'/api/oidc/clients/{client_id}/allowed-user-groups',
            data={'userGroupIds': list(group_ids)},
        )
