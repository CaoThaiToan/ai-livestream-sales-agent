# Week 9 technical fixtures — simulated, pending human review

`technical_fixture/products.json` is an exact byte copy of the existing
simulated 15-product catalog. `policies.json` contains separate engineering
rules used to test generic structured-policy import/evaluation. It is **not**
an extraction or a reviewed interpretation of `data/store_policy.md`.

No Quỳnh production handoff, reviewed dictionary, locked gold answers,
reviewer identities or acceptance evidence is supplied here. `pack_kind` is
classification, never proof of human review. All sources declare simulated
and pending; snapshot labels are actual SHA256 content addresses.

Regenerate with `python tests/fixtures/week9/generate_technical_fixture.py`.
See `docs/week9_graph_contract.md` for the actual importer interface. Runtime
artifacts belong in ignored `.week9-build`, not this fixture directory.
