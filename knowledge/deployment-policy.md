---
id: deployment-policy
title: Production Deployment Policy
category: Release Management
kind: policy
owner: Platform Engineering
last_updated: 2026-09-02
status: active
summary: Production deployments need passing CI, an approved pull request, a rollback plan, and documented status.
---

# Production Deployment Policy

At Northwind, merging to `main` triggers the CI/CD pipeline, which deploys to production automatically once all checks pass. Because a merge is effectively a deployment, the rules below apply at merge time.

## Continuous integration

- All production deployments must pass CI.

Do not skip, disable, or override failing checks to get a change out. If CI is broken for reasons unrelated to your change, ask in #platform before merging.

## Code review

- Production changes require an approved pull request.

Pushing directly to `main` and self-approving pull requests are not permitted.

## Rollback

- Every production change must have a documented rollback plan.

A rollback plan states how to revert the change (for example, revert commit, feature-flag off, or migration down-script) and who will do it. Add it to the pull request description.

## High-risk changes

- High-risk changes require additional review.

High-risk changes include database migrations, authentication or permission changes, billing and payment logic, and infrastructure changes. These need a second reviewer from the owning team.

## Documentation

- Deployment status must be documented.

Post the deployment outcome in #releases, including any follow-up actions.
