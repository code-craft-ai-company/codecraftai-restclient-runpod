=========================================
Code Craft AI Rest Client - RunPod
=========================================

The ``codecraftai-restclient-runpod`` package is the venue-specific REST client for RunPod, a
GPU cloud whose primary unit of provisioning is the container *pod* rather than the VM.
The provider exposes secure-cloud and community-cloud capacity tiers, pod templates,
GPU-type and region catalogs, persistent network volumes, and a small lifecycle surface
for pods. The container-first shape makes RunPod a natural ``WorkloadVenue`` rather than a
``CloudVenue`` in the neutral provisioning model.

Highlights
==========

- ``RunpodClient`` — a ``RestClientBase`` subclass for the RunPod REST API v2 (``https://api.runpod.io/v2``; REST v1 was retired on 2026-11-15) covering authentication, GPU-type and pod-template enumeration, and region catalogs.
- Hand-authored against the official v2 OpenAPI document saved in ``specs/runpod-client/``; contract tests check every call against it.
- Network-volume lifecycle — create, inspect, and delete persistent network volumes.
- Pod lifecycle — launch, inspect, stop, start, and terminate container pods across secure-cloud and community-cloud tiers.
- Scope boundary — multi-node training shapes are out of scope at the client level; the provisioner composes per-pod calls to express them.
- Aspects-driven transport — every behaviour-bearing call accepts ``aspects: Optional[AspectsRunpod] = None`` (omitted means the client's constructor aspects, default ``DEFAULT_RUNPOD_ASPECTS``); credentials enter as typed ``RunpodApiKeyCredential`` instances from ``codecraftai-credentials``.

Repository Structure
====================

- ``development/`` - Runtime environment scripts.
- ``repository-setup/`` - Repository homing and setup scripts.
- ``source/packages/ccai/restclient/runpod/`` - Package source code.
- ``source/testroots/testbase/ccai/tests/restclient/runpod/`` - TestBase test roots.
- ``specs/`` - Requirements, design, and task documentation (Kiro-style).
- ``userguide/`` - Standards, conventions, and documentation.

Environment Setup
=================

When working in a Codex container:

.. code-block:: bash

   ./development/setup-agent-container

For local development:

.. code-block:: bash

   ./repository-setup/rehome-repository
   ./development/setup-environment

Running Tests
=============

.. code-block:: bash

   source .venv/bin/activate
   testbase testing run --root ./source/testroots/testbase --includes=testbase.ccai.tests

Standards and Conventions
=========================

- Naming conventions: ``userguide/10-02-naming-conventions.rst``
- Code organization: ``userguide/10-01-code-organization.rst``
- Coding standards: ``userguide/10-00-coding-standards.rst``

Additional Resources
====================

- User guide entry point: ``userguide/userguide.rst``
