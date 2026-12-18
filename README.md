# Ground Checker

Check English answer claims against a policy locally with Python 3.14.
Only the standard library is used. No installation, keys or network access are needed.

Run from the project directory with the Python 3.14 environment active.

```sh
python main.py --policy examples/travel_and_expense_reimbursement_policy.txt --answer examples/answer.txt
```

To check the additional travel and expense claims in `more_statements.txt`
at the project root, run

```sh
python main.py --policy examples/travel_and_expense_reimbursement_policy.txt --answer more_statements.txt
```

Run the test suite with

```sh
python -m unittest -v
```

Both inputs must be nonempty UTF-8 text files. Invalid arguments or unreadable,
empty or incorrectly encoded files produce an error on stderr and exit code 2.
Successful checks exit with 0 regardless of verdicts and print a JSON array to
stdout. Each entry contains the original claim, verdict, policy evidence and reason.

```json
{
  "claim": "Rail: Standard/Coach class for trips under 6 hours.",
  "verdict": "CONTRADICTED",
  "evidence": "Rail: Standard/Coach class for trips under 4 hours.",
  "reason": "The stated policy limit differs."
}
```

## Decision rules

The checker splits on sentence endings followed by whitespace, line breaks,
bullets and semicolons. It preserves claim order and duplicates. It normalizes
case, common synonyms and numeric bounds, then compares each claim with each
policy statement. Coverage is the fraction of distinct normalized claim tokens
found in the statement. Generic overlap such as “employees receive” alone
does not connect different topics.

1. **CONTRADICTED** takes priority. With matching topic words, the checker looks
   for opposite polarity, disjoint numeric ranges or different stated limits
   of the same kind. Numeric conflicts require one quantity per side and matching units.
2. **SUPPORTED** requires at least 80% coverage and matching topic words,
   quantities and obligation markers.
3. **PARTIALLY_SUPPORTED** requires at least 40% coverage and relevant overlap.
4. **UNSUPPORTED** means no candidate qualified. Evidence is null.

The first conflict wins. Otherwise full matches rank above partial ones,
then higher coverage wins, with ties resolved in policy order.

## Limitations

These thresholds are heuristics. Word sets ignore order and can confuse who did
what to whom. Unlisted paraphrases, abbreviations, exceptions, negation scope,
unit conversions and multiple quantities can lead to incorrect verdicts.
Each claim is checked against individual statements without combining evidence.
Review the quoted evidence before relying on a verdict.
