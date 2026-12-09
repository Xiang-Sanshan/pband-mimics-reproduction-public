# Archived outputs

`Fig6_receipt_summary.svg` shows the endpoint estimates and intervals from the Fig. 6 fit records. [Figure 6 data and commands](../FIGURE6.md)

Table 3 belongs to manuscript version 3.0. To recalculate it from the archived paired responses, run the following command from the repository root.

```sh
python -B tools/reproduce.py table3 --out outputs/history-final30
```

The table and its statistics are saved in `outputs/history-final30/table03/`. The [source record](../paper/tables/table03/provenance.json) identifies the inputs and reference output.
