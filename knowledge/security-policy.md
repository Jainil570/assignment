---
id: security-policy
title: Security Policy
category: Security
kind: policy
owner: Security
last_updated: 2026-08-21
status: active
summary: Protect production secrets, credentials and customer data; escalate security incidents.
---

# Security Policy

## Secrets and credentials

- Never expose production secrets.
- Never commit API keys or credentials.

Production secrets live in the secrets manager. Engineers request access through the access-request process; secrets are never shared in chat, tickets, documents, or AI tools. If a secret is exposed, treat it as a security incident and rotate it.

## Customer data

- Customer data must not be copied into unapproved external AI tools.

Approved AI tools are listed on the internal AI tools page. Use anonymised or synthetic data when you need examples.

## Incident escalation

- Security incidents must be escalated.

Report suspected incidents immediately in #security-incidents or by paging the security on-call. Do not attempt to investigate or hide an incident on your own.
