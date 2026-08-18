# -*- coding: utf-8 -*-
# Copyright: (c) 2024, Joe Stump <joe@joestump.net>
# MIT License (see LICENSE)

from __future__ import absolute_import, division, print_function
__metaclass__ = type


class ModuleDocFragment:

    DOCUMENTATION = r'''
options:
    pocket_id_url:
        description:
            - Base URL of the Pocket-ID instance.
            - For example, C(https://identity.example.com).
        type: str
        required: true
    pocket_id_api_key:
        description:
            - API key for authenticating with Pocket-ID.
            - Can also be set via the C(POCKET_ID_API_KEY) environment variable.
        type: str
        required: true
    validate_certs:
        description:
            - Whether to validate SSL certificates.
        type: bool
        default: true
    timeout:
        description:
            - Request timeout in seconds.
        type: int
        default: 30
notes:
    - This module requires the Pocket-ID API to be accessible.
    - API keys can be generated in the Pocket-ID admin interface.
'''
