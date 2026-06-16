# se-openflow-fit-evaluator

Evaluate a customer's fit for Snowflake OpenFlow versus alternatives (Fivetran, Matillion, ...) and produce a branded HTML scorecard with a tiered recommendation.

**Triggers:** "openflow fit", "evaluate openflow", "openflow scorecard", "should we position openflow".

**Prerequisites:** Python 3 (for the bundled style-guard hook).

## Install
```json
{ "plugins": ["https://github.com/sfc-gh-ldeleyritz/commercial-plugin-library/tree/main/plugins/se-openflow-fit-evaluator"] }
```

## Layout
```
se-openflow-fit-evaluator/
  .cortex-plugin/plugin.json
  config.json   .gitignore
  hooks/  hooks.json  style-guard.py
  skills/openflow-fit-evaluator/SKILL.md  (+ templates/)
```
