# Figures in the final Linux report

| Figure | Contents | Evidence source |
|---|---|---|
| 1 | MPTCP application, sender scheduler, two subflows, and receiver | Inline TikZ in `ENDSEM_BTP_REPORT.tex` |
| 2 | Client, router, and server namespaces with two routed veth paths | `figures/fig08_linux_testbed_topology.pdf` |
| 3 | Goodput for all six valid 16 MiB handoff transfers | Inline TikZ; values in `results/linux_scheduler/fresh_handoff_20261208/runs.csv` |
| 4 | Completion time for the same six transfers | Inline TikZ; values in `results/linux_scheduler/fresh_handoff_20261208/runs.csv` |
| 5 | Path 2 scheduler-call share before and after handoff in the three proposed-kernel runs | Inline TikZ; trace summaries in the proposed-run directories |

Legacy simulation figures are preserved as project assets and do not appear in the final report.
