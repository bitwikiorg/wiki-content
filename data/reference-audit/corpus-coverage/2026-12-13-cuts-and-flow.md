# Connectivity and maximum flow, December 13

Parent: `8073008066bb18626660a0771c1d2b8e715881c7`. Five comparison receipts for two previously unsearched subjects; six source paths checked for the claims below, five changed. This is a selected-claim batch, not a completed review of either subject or an exhaustive bibliography.

| BITwiki subject | External comparison and useful gap | What changes, and why |
| --- | --- | --- |
| Connectivity (graph theory) | [Wikipedia: Connectivity](https://en.wikipedia.org/wiki/Connectivity_(graph_theory)#Menger%27s_theorem) and [Menger's theorem](https://en.wikipedia.org/wiki/Menger%27s_theorem#Statement) distinguish the local vertex and edge versions. [PlanetMath: connected graph](https://planetmath.org/connectedgraph) is narrower: reachability and components, not local cuts. | Main states finite-undirected scope and terminal conditions, adds a primary historical reference, and links to maximum flow. Simple uses a four-station example. Technical explains how the direct edge changes the adjacent-terminal case. |
| Maximum flow problem | [Wikipedia: Maximum flow problem](https://en.wikipedia.org/wiki/Maximum_flow_problem#Solutions) surveys algorithms; [Wikibooks: Algorithms](https://en.wikibooks.org/wiki/Algorithms/Print_version#Maximum_Flow_in_weighted_graphs) describes residual BFS but phrases the reachable vertex set as being “in the minimum cut.” | Main now says what shortest means in Edmonds–Karp and points to the existing worked example. Technical separates reachable vertices (one side of a cut) from the actual cut edges. Keep Simple's capacity-certificate example and Technical's reverse-flow example. |

## References examined for these edits

- **Menger, 1927**, [10.4064/fm-10-1-96-115](https://doi.org/10.4064/fm-10-1-96-115): historical source located via the theorem bibliography, bibliographic identity verified against the publisher. The table of modern conditions is not attributed to the original wording.
- **Diestel, fifth edition**, [10.1007/978-3-662-53622-3](https://doi.org/10.1007/978-3-662-53622-3), §3.3, Corollary 3.3.5 and Theorem 3.3.6 proof: checked the exact formulation and handling of the direct edge. Already cited elsewhere in the connectivity article; this adds claim-specific locators rather than another work.
- **Edmonds and Karp, 1972**, [10.1145/321694.321699](https://doi.org/10.1145/321694.321699), [original text](https://web.eecs.umich.edu/~pettie/matching/Edmonds-Karp-network-flow.pdf), §1.2 and Theorem 1: looked up from the comparator algorithm coverage. Minimum means number of residual arcs; the theorem bounds augmentations. The same DOI was already cited in Technical for the residual example.
- **Ford and Fulkerson, 1956**, [10.4153/CJM-1956-045-5](https://doi.org/10.4153/CJM-1956-045-5): existing reference retained for the cut certificate; not a newly harvested work.

Wikipedia, Wikibooks and PlanetMath are comparison records, not citations of record for the mathematical claims. Claims outside these sections, the complete external bibliographies and native MediaWiki rendering remain pending.
