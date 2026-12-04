---
id: friday-release-policy
title: Friday Release Policy
category: Release Management
kind: policy
owner: Platform Engineering
last_updated: 2026-10-14
status: active
summary: Friday production releases require explicit, prior approval from the current on-call engineer.
---

# Friday Release Policy

Northwind's on-call engineer carries the operational risk of anything that reaches production late in the week. Weekend incidents are slower to resolve because fewer people are available, so Friday releases are gated on the person who will be paged if something goes wrong.

## Approval requirement

- Friday production releases require explicit approval from the current on-call engineer.
- The approval must be obtained before deployment.
- Merging a pull request does not constitute approval.
- CI/CD automation does not override the approval requirement.

Approval should be explicit and written (for example, a reply in the #releases channel or on the release ticket) so it can be referenced later. "Nobody objected" is not approval.

## When the on-call engineer is unavailable

- If the on-call engineer cannot be reached, postpone the release until the next approved release window.

The next approved release window is Monday morning unless the on-call engineer agrees otherwise.

## Emergency releases

- Emergency releases require explicit on-call approval and a documented incident justification.

An emergency release is one that fixes an active customer-impacting incident. The incident ticket must explain why the change cannot wait for the next release window.

## Why this policy exists

In 2025, two Friday-evening releases caused weekend incidents that took over 10 hours to resolve. Both were small changes merged by engineers who assumed CI passing meant the change was safe to ship. This policy keeps the on-call engineer informed and in control of weekend risk.
