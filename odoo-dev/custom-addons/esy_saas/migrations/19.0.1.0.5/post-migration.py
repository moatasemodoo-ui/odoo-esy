# -*- coding: utf-8 -*-
"""Migration to 19.0.1.0.5: fill the default plans' allowed modules.

The ``post_init_hook`` only runs on a FRESH install, so databases
where ``esy_saas`` was already installed keep empty
``allowed_module_ids`` on the three default plans after an upgrade —
and provisioning would then install no modules. This migration runs
the same fill logic on upgrade (it only touches plans whose module
list is still empty, so owner edits are never overwritten).
"""
import logging

from odoo import api

from odoo.addons.esy_saas.hooks import post_init_hook

_logger = logging.getLogger(__name__)


def migrate(cr, registry):
    env = api.Environment(cr, 1, {})
    _logger.info("esy_saas: filling default plans' allowed modules (upgrade).")
    post_init_hook(env)
