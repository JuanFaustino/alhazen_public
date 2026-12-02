# Reports

Interactive reports of the results, one per instance and method:
`<instance>_exact.html` for the exact method and `<instance>_nsga2.html` for
the non-dominated union of the five NSGA-II runs. Each file is self-contained
and opens in a browser without an internet connection.

Start at `index.html`: one row per instance, with the settings, the number of
non-dominated points, the running times and the gaps of the two methods side
by side, and a link to each report.

A report shows the front of the method (in the NSGA-II reports, with the front
of the exact method overlaid), the indicators of the selected solution, the
map of the network and the flow of vehicles between each store and each
facility. Clicking a point of the front selects the solution; clicking a
facility on the map highlights its connections.

Store identifiers (`L001`, `R001`, ...) are those of
[`../data/`](../data/). The reports were produced from the same results
published in [`../results/`](../results/).
