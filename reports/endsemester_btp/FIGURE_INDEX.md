# Figure index and evidence notes

Every figure is provided as both PDF (vector, preferred for LaTeX) and PNG (300 dpi). Figures 2–7 are generated from the report-aligned simulation data; Figures 8–11 use Linux testbed configuration or archived Linux observations.

| No. | File stem | Report content and evidence source | Interpretation limit |
|---:|---|---|---|
| 1 | `fig01_project_architecture` | Project workflow and the separation between the Python model and Linux MPTCP validation. | Conceptual overview; it is not a performance result. |
| 2 | `fig02_sim_goodput` | Mean modeled goodput by scheduler and scenario, calculated from five seeded runs per cell. | Discrete-event model output; not measured network goodput. |
| 3 | `fig03_sim_completion_time` | Mean modeled completion time by scheduler and scenario, with descriptive 95% margins. | Model output; small seed count means margins are descriptive, not inferential. |
| 4 | `fig04_sim_tail_delay` | Modeled p95 and p99 delay across the four scenarios. | Simulated packet arrival delay, not physical network RTT. |
| 5 | `fig05_sim_proxy_metrics` | First-attempt loss events and out-of-order-byte proxy values. | Neither panel is a packet-capture retransmission count or receiver-buffer measurement. |
| 6 | `fig06_sim_adaptation` | Model adaptation delay for handoff and burst-loss scenarios. | Depends on the stated rolling-window and 10-percentage-point threshold; N/A means no qualifying event response. |
| 7 | `fig07_seed0_path_share` | Rolling Wi-Fi packet share for a representative seed-0 run, with event markers. | One illustrative seed, not a multi-seed average. |
| 8 | `fig08_linux_testbed_topology` | Client, router, and server namespaces connected through two veth paths in the Debian Linux guest. | Diagram of a virtual testbed, not a physical Wi-Fi/cellular setup. |
| 9 | `fig09_linux_path_choice` | Client-to-server scheduler invocation counts before and after handoff, parsed from the proposed-kernel trace. | Counts are scheduler decisions, not packet or byte shares; only the proposed run is represented. |
| 10 | `fig10_linux_16m_observation` | Elapsed time and goodput for one valid 16 MiB stock run and one proposed-kernel run. | Different kernel releases and unseeded loss; descriptive only, not a controlled performance claim. |
| 11 | `fig11_linux_64m_feasibility` | Three separate stock-kernel 64 MiB handoff runs. | Feasibility/repeatability observations, not repetitions of the proposed-kernel comparison. |

The underlying source records are indexed in `data/`. The asset-generation code is in `scripts/generate_report_assets.py`.
