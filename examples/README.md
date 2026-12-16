# statLens example

One complete example: the input of an analysis and its results. The data are GSE326073, liver RNA-seq of female mice treated with dihydrotestosterone (DHT) or vehicle (Veh), four mice each. These are the results shown in the application figure of the paper. The input files include a cleaned study description, a sample metadata and a count matrix of 14,371 genes, 

- `input/`: the count matrix (14,371 genes × 8 samples), the sample metadata and the study description.
- `output/`: the results of the differential expression analysis of DHT against Veh: the table of all genes (`results.csv`), the significant genes (`fdr_significant_features_annotated.csv`, `significant_features.csv`, `DEG_up_in_DHT.csv`, `DEG_down_in_DHT.csv`), the normalized counts, and two summaries of the analysis (`analysis_summary.json`, `deg_summary.json`).
