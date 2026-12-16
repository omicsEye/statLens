### Cell 0:
```python
%load_ext rpy2.ipython
```
### Cell 1:
```python
import pandas as pd, numpy as np

meta = pd.read_csv("metadata.tsv", sep="\t", dtype=str)
print("metadata shape:", meta.shape)
print("columns:", list(meta.columns))
print()
print(meta.to_string())

```
### Output 1:
```
metadata shape: (9, 22)
columns: ['sample_id', 'group', 'time', 'batch', 'original_sample_id', 'study_id', 'organism', 'tissue', 'specimen', 'cell_type', 'treatment', 'age', 'src_batch', 'platform', 'assay', 'source_file', 'title_short', 'sample_description', 'instrument', 'strain', 'characteristics', 'condition']

   sample_id                          group             time batch                            original_sample_id   study_id      organism       tissue     specimen                cell_type                      treatment              age src_batch  platform    assay                     source_file                                   title_short sample_description   instrument   strain                                                                                                                                        characteristics      condition
0   HSCaged1                        control    >80 weeks old     1                RNA-Seq - HSC - aged control 1  GSE233985  Mus musculus  Bone marrow  Bone marrow  Hemtopoietic stem cells                        control    >80 weeks old         1  GPL21626  RNA-Seq  GSE233985_series_matrix.txt.gz                RNA-Seq - HSC - aged control 1           HSCaged1  NextSeq 550  C57BL/6                        tissue=Bone marrow; strain=C57BL/6; cell type=Hemtopoietic stem cells; age=>80 weeks old; treatment=control; sequencing batch=1   aged_control
1   HSCaged2                        control    >80 weeks old     2               
<...output limited...>
one marrow  Hemtopoietic stem cells                        control  10-16 weeks old       1+3  GPL21626  RNA-Seq  GSE233985_series_matrix.txt.gz               RNA-Seq - HSC - young control 1          HSCyoung1  NextSeq 550  C57BL/6                    tissue=Bone marrow; strain=C57BL/6; cell type=Hemtopoietic stem cells; age=10-16 weeks old; treatment=control; sequencing batch=1+3  young_control
7  HSCyoung2                        control  10-16 weeks old     2               RNA-Seq - HSC - young control 2  GSE233985  Mus musculus  Bone marrow  Bone marrow  Hemtopoietic stem cells                        control  10-16 weeks old         2  GPL21626  RNA-Seq  GSE233985_series_matrix.txt.gz               RNA-Seq - HSC - young control 2          HSCyoung2  NextSeq 550  C57BL/6                      tissue=Bone marrow; strain=C57BL/6; cell type=Hemtopoietic stem cells; age=10-16 weeks old; treatment=control; sequencing batch=2  young_control
8  HSCyoung3                        control  10-16 weeks old     3               RNA-Seq - HSC - young control 3  GSE233985  Mus musculus  Bone marrow  Bone marrow  Hemtopoietic stem cells                        control  10-16 weeks old         3  GPL21626  RNA-Seq  GSE233985_series_matrix.txt.gz               RNA-Seq - HSC - young control 3          HSCyoung3  NextSeq 550  C57BL/6                      tissue=Bone marrow; strain=C57BL/6; cell type=Hemtopoietic stem cells; age=10-16 weeks old; treatment=control; sequencing batch=3  young_control

```
### Cell 2:
```python
print(meta[['sample_id','group','treatment','age','condition','batch','src_batch']].to_string(index=False))
print()
print("condition counts:\n", meta['condition'].value_counts())
print()
print("Original sample ids / descriptions:")
print(meta[['sample_id','original_sample_id','sample_description']].to_string(index=False))

```
### Output 2:
```
sample_id                         group                     treatment             age     condition batch src_batch
 HSCaged1                       control                       control   >80 weeks old  aged_control     1         1
 HSCaged2                       control                       control   >80 weeks old  aged_control     2         2
 HSCaged3                       control                       control   >80 weeks old  aged_control     3         3
HSCrhoai1 RhoA-inhibitor (Ri) treatment RhoA-inhibitor (Ri) treatment   >80 weeks old       aged_Ri     1         1
HSCrhoai2 RhoA-inhibitor (Ri) treatment RhoA-inhibitor (Ri) treatment   >80 weeks old       aged_Ri     2         2
HSCrhoai3 RhoA-inhibitor (Ri) treatment RhoA-inhibitor (Ri) treatment   >80 weeks old       aged_Ri     2         2
HSCyoung1                       control                       control 10-16 weeks old young_control   1+3       1+3
HSCyoung2                       control                       control 10-16 weeks old young_control     2         2
HSCyoung3                       control                       control 10-16 weeks old young_control     3         3

condition counts:
 condition
aged_control     3
aged_Ri          3
young_control    3
Name: count, dtype: int64

Original sample ids / descriptions:
sample_id                           original_sample_id sample_description
 HSCaged1               RNA-Seq - HSC - aged control 1           HSCaged1
 HSCaged2               RNA-Seq - HSC - aged control 2           HSCaged2
 HSCaged3               RNA-Seq - HSC - aged control 3           HSCaged3
HSCrhoai1 RNA-Seq - HSC - aged + RhoA-inhibitor (Ri) 1          HSCrhoai1
HSCrhoai2 RNA-Seq - HSC - aged + RhoA-inhibitor (Ri) 2          HSCrhoai2
HSCrhoai3 RNA-Seq - HSC - aged + RhoA-inhibitor (Ri) 3          HSCrhoai3
HSCyoung1              RNA-Seq - HSC - young control 1          HSCyoung1
HSCyoung2              RNA-Seq - HSC - young control 2          HSCyoung2
HSCyoung3              RNA-Seq - HSC - young control 3          HSCyoung3

```
### Cell 3:
```python
mat = pd.read_csv("omics_feature_matrix.tsv", sep="\t")
print("matrix shape:", mat.shape)
print("first column name:", mat.columns[0])
print("columns:", list(mat.columns))
print()
print(mat.iloc[:5, :6].to_string())

```
### Output 3:
```
matrix shape: (21939, 10)
first column name: gene_id
columns: ['gene_id', 'HSCaged1', 'HSCaged2', 'HSCaged3', 'HSCrhoai1', 'HSCrhoai2', 'HSCrhoai3', 'HSCyoung1', 'HSCyoung2', 'HSCyoung3']

  gene_id  HSCaged1  HSCaged2  HSCaged3  HSCrhoai1  HSCrhoai2
0    Xkr4         0         6         2          0          0
1     Rp1         0         2         0          1          5
2   Sox17         0         3         0          2          0
3  Mrpl15      8831      8620     11180       6653      10257
4  Lypla1      1680      2126      3098       2268       2526

```
### Cell 4:
```python
X = mat.set_index('gene_id')
print("dtypes unique:", X.dtypes.unique())
print("min value:", X.values.min(), " max:", X.values.max())
vals = X.values.ravel()
print("all integers?", np.all(vals == np.round(vals)))
print("any negative?", (vals < 0).any())
print("any NaN?", np.isnan(X.values.astype(float)).any())
print("fraction of zeros: %.3f" % (vals == 0).mean())
print()
print("Column sums (library sizes) and summary stats:")
desc = pd.DataFrame({
    'sum': X.sum(axis=0),
    'mean': X.mean(axis=0).round(2),
    'median': X.median(axis=0),
    'max': X.max(axis=0),
    'nonzero_genes': (X > 0).sum(axis=0),
})
print(desc.to_string())

```
### Output 4:
```
dtypes unique: [dtype('int64')]
min value: 0  max: 2663883
all integers? True
any negative? False
any NaN? False
fraction of zeros: 0.203

Column sums (library sizes) and summary stats:
                sum     mean  median      max  nonzero_genes
HSCaged1   72502983  3304.75   114.0  2349467          15024
HSCaged2   57374306  2615.17    84.0  1386530          17987
HSCaged3   57045825  2600.20   119.0  1317788          15645
HSCrhoai1  37711908  1718.94    38.0  1925492          15532
HSCrhoai2  55708139  2539.23    90.0  2663883          15117
HSCrhoai3  38447680  1752.48    46.0  2151622          16333
HSCyoung1  53726577  2448.91    43.0  1975123          21213
HSCyoung2  35974646  1639.76    23.0   694725          20446
HSCyoung3  34357928  1566.07    39.0   870796          20129

```
### Cell 5:
```python
# Q2 support: What family of distribution fits the counts?
# Counts are non-negative integers covering a huge dynamic range (0 to 2.6e6);
# check whether variance grows with the mean faster than linearly (overdispersion,
# i.e. negative-binomial-like rather than Poisson or Gaussian).
aged_cols = ['HSCaged1','HSCaged2','HSCaged3','HSCrhoai1','HSCrhoai2','HSCrhoai3']
A = X[aged_cols]

mean_ = A.mean(axis=1)
var_  = A.var(axis=1, ddof=1)

bins = pd.cut(mean_, bins=[0,1,5,20,100,500,2000,1e4,1e5,1e6,3e6], include_lowest=True)
tab = pd.DataFrame({'mean':mean_, 'var':var_, 'bin':bins}).groupby('bin', observed=True).agg(
        n_genes=('mean','size'), mean_of_means=('mean','mean'), median_var=('var','median'))
tab['var_over_mean'] = (tab['median_var']/tab['mean_of_means']).round(2)
print("Mean-variance relationship across the 6 aged samples (per gene):")
print(tab.round(2).to_string())
print()
print("Fraction of genes with var > mean (overdispersion vs Poisson): %.3f" %
      (var_ > mean_).mean())
print("Median var/mean ratio over genes with mean>10: %.2f" %
      (var_/mean_)[mean_ > 10].median())
print()
print("Count value distribution across the 6 aged samples:")
print("  min=%.0f  max=%.0f  %% zeros=%.1f  %% of entries <10=%.1f" %
      (A.values.min(), A.values.max(), 100*(A.values==0).mean(), 100*(A.values<10).mean()))
print("  number of distinct integer values:", len(np.unique(A.values)))
print()
print("Continuous, non-integer-looking values would indicate log/normalised data;")
print("here every entry is a whole number, the range is 0 -> millions, and the")
print("per-column totals differ by up to ~2-fold => raw (unnormalised) counts.")

```
### Output 5:
```
Mean-variance relationship across the 6 aged samples (per gene):
                        n_genes  mean_of_means    median_var  var_over_mean
bin                                                                        
(-0.001, 1.0]              5247           0.34  2.700000e-01           0.78
(1.0, 5.0]                 2299           2.30  6.300000e+00           2.74
(5.0, 20.0]                1362          11.20  2.336300e+02          20.86
(20.0, 100.0]              1902          51.42  3.607620e+03          70.16
(100.0, 500.0]             2792         271.27  3.814848e+04         140.63
(500.0, 2000.0]            3932        1092.81  2.799320e+05         256.16
(2000.0, 10000.0]          3381        4355.99  2.139522e+06         491.17
(10000.0, 100000.0]         986       23626.70  4.025084e+07        1703.62
(100000.0, 1000000.0]        37      215352.37  3.767895e+09       17496.42
(1000000.0, 3000000.0]        1     1965797.00  2.852296e+11      145096.17

Fraction of genes with var > mean (overdispersion vs Poisson): 0.894
Median var/mean ratio over genes with mean>10: 247.28

Count value distribution across the 6 aged samples:
  min=0  max=2663883  % zeros=27.3  % of entries <10=43.2
  number of distinct integer values: 13725

Continuous, non-integer-looking values would indicate log/normalised data;
here every entry is a whole number, the range is 0 -> millions, and the
per-column totals differ by up to ~2-fold => raw (unnormalised) counts.

```
### Cell 6:
```python
# Q2 support (continued): quantify how badly a Poisson model is violated and
# whether a quasi-Poisson/NB dispersion is needed.
# NB: Var = mu + mu^2/size (alpha = 1/size). Estimate a rough tag-wise alpha from
# the 6 aged samples with a crude moment estimator on the log scale.
A_pos = A[(A.mean(axis=1) > 50)]          # focus on reasonably expressed genes
mu = A_pos.mean(axis=1)
v  = A_pos.var(axis=1, ddof=1)
alpha_mom = ((v - mu) / mu**2)
print("Genes with mean>50 (n=%d):" % len(mu))
print("  median moment-based NB dispersion alpha = %.4f" % alpha_mom.median())
print("  i.e. after accounting for Poisson noise, extra-Poisson variance remains")
print("  for %.1f%% of these genes (variance > mu)." % (100*(v > mu).mean()))
print()
# A Poisson GLM would assume Var == mean; check observed vs Poisson expected SD
print("Observed SD vs Poisson SD (sqrt(mu)) for mean>50 genes:")
cmp = pd.DataFrame({'mu':mu, 'obs_sd':np.sqrt(v), 'pois_sd':np.sqrt(mu)})
print(cmp.describe().round(2).to_string())
print()
print("Conclusion: data are counts (integers, 0..2.7e6) that are strongly")
print("overdispersed relative to Poisson (var/mean >> 1 at every expression level),")
print("with unequal library sizes that must be offset -> a negative binomial GLM.")

```
### Output 6:
```
Genes with mean>50 (n=12010):
  median moment-based NB dispersion alpha = 0.2784
  i.e. after accounting for Poisson noise, extra-Poisson variance remains
  for 100.0% of these genes (variance > mu).

Observed SD vs Poisson SD (sqrt(mu)) for mean>50 genes:
               mu     obs_sd   pois_sd
count    12010.00   12010.00  12010.00
mean      4419.32    1813.18     46.61
std      24519.79    8664.46     47.40
min         50.17      15.28      7.08
25%        371.33     247.45     19.27
50%       1152.33     574.38     33.95
75%       3324.00    1337.34     57.65
max    1965797.00  534068.92   1402.07

Conclusion: data are counts (integers, 0..2.7e6) that are strongly
overdispersed relative to Poisson (var/mean >> 1 at every expression level),
with unequal library sizes that must be offset -> a negative binomial GLM.

```
### Cell 7:
```python
# Q3 support: structure of the PRIMARY question
# The study description states the question explicitly:
#   "which genes are differentially expressed in aged LT-HSCs treated with the RhoA
#    inhibitor (aged_Ri) compared with untreated aged LT-HSCs (aged_control)"
# and states that only the 6 samples with condition in {aged_control, aged_Ri}
# belong to this question (young_control samples are NOT part of it).
#
# So although the experiment has 3 conditions, the primary question singles out ONE
# pair of levels of a single factor (Ri treatment within aged cells):
#   -> a basic two-group comparison (BG), not an omnibus 3-group test (MG),
#      not a time course (TC: there is no time variable -- `time`/`age` hold donor
#      age, and all samples were collected at the end of the 16 h culture),
#      and not group x time (GT).
sub = meta[meta['condition'].isin(['aged_control','aged_Ri'])].copy()
print("Samples belonging to the primary question (n=%d):" % len(sub))
print(sub[['sample_id','condition','batch','age']].to_string(index=False))
print()
print("Unique `age` within this subset:", sub['age'].unique())
print("Unique `time` values overall:",
      meta['time'].unique(), "-> these are donor ages, not sampling times")
print()
print("Levels of the factor to be compared:",
      sorted(sub['condition'].unique()), "-> exactly 2 levels, 3 replicates each.")
print()
# Show that within the aged subset `treatment` is identical to `condition`
print("Contingency condition x treatment within the subset (shows they are the same factor):")
print(pd.crosstab(sub['condition'], sub['treatment']).to_string())
print()
print("=> Two-group comparison (BG): aged_Ri vs aged_control.")

```
### Output 7:
```
Samples belonging to the primary question (n=6):
sample_id    condition batch           age
 HSCaged1 aged_control     1 >80 weeks old
 HSCaged2 aged_control     2 >80 weeks old
 HSCaged3 aged_control     3 >80 weeks old
HSCrhoai1      aged_Ri     1 >80 weeks old
HSCrhoai2      aged_Ri     2 >80 weeks old
HSCrhoai3      aged_Ri     2 >80 weeks old

Unique `age` within this subset: ['>80 weeks old']
Unique `time` values overall: ['>80 weeks old' '10-16 weeks old'] -> these are donor ages, not sampling times

Levels of the factor to be compared: ['aged_Ri', 'aged_control'] -> exactly 2 levels, 3 replicates each.

Contingency condition x treatment within the subset (shows they are the same factor):
treatment     RhoA-inhibitor (Ri) treatment  control
condition                                           
aged_Ri                                   3        0
aged_control                              0        3

=> Two-group comparison (BG): aged_Ri vs aged_control.

```
### Cell 8:
```python
# Q4 support: are the 6 aged samples independent, or are there paired/repeated units?
# Evidence from the study description (quoted) and from the metadata:
#  - "Each sample is one cultured population of sorted LT-HSCs and one library;
#     there are no technical replicates."  -> no technical replicate pairing
#  - "No mouse or sort identifiers are recorded, and no record links an aged control
#     to a particular Ri-treated sample; the numbers 1 to 3 in the sample names only
#     count the samples within each condition."  -> no subject/unit identifier exists
#  - batch codes are undocumented and not usable as a blocking unit.
print("Distinct subject/mouse/donor/replicate-unit columns present in metadata:")
cand = [c for c in meta.columns if any(k in c.lower() for k in
        ['mouse','donor','subject','animal','sort','rep','pair','individual','unit'])]
print("  ", cand if cand else "NONE")
print()
print("Per-sample metadata columns (one value per sample, n=%d unique each):" % len(meta))
for c in meta.columns:
    if meta[c].nunique() == len(meta):
        print("   %-20s unique per sample -> cannot define a shared unit" % c)
print()
print("The apparent '1,2,3' suffix is a within-condition counter, not a shared unit:")
suffix = meta['sample_id'].str.extract(r'(\d)$')[0]
print(pd.crosstab(meta['condition'], suffix).to_string())
print()
print("Nothing in the metadata pairs HSCaged1 with HSCrhoai1: the two are simply the")
print("1st sample of their own condition, sorted independently => samples are")
print("independent biological replicates of the condition they belong to.")
print()
# Empirical check: no correlation structure suggesting a shared unit
lc = np.log2(X[aged_cols] + 1)
print("Spearman correlation among the 6 aged samples:")
print(lc.corr(method='spearman').round(3).to_string())

```
### Output 8:
```
Distinct subject/mouse/donor/replicate-unit columns present in metadata:
   NONE

Per-sample metadata columns (one value per sample, n=9 unique each):
   sample_id            unique per sample -> cannot define a shared unit
   original_sample_id   unique per sample -> cannot define a shared unit
   title_short          unique per sample -> cannot define a shared unit
   sample_description   unique per sample -> cannot define a shared unit

The apparent '1,2,3' suffix is a within-condition counter, not a shared unit:
0              1  2  3
condition             
aged_Ri        1  1  1
aged_control   1  1  1
young_control  1  1  1

Nothing in the metadata pairs HSCaged1 with HSCrhoai1: the two are simply the
1st sample of their own condition, sorted independently => samples are
independent biological replicates of the condition they belong to.

Spearman correlation among the 6 aged samples:
           HSCaged1  HSCaged2  HSCaged3  HSCrhoai1  HSCrhoai2  HSCrhoai3
HSCaged1      1.000     0.906     0.907      0.900      0.922      0.904
HSCaged2      0.906     1.000     0.907      0.890      0.912      0.906
HSCaged3      0.907     0.907     1.000      0.886      0.910      0.898
HSCrhoai1     0.900     0.890     0.886      1.000      0.915      0.911
HSCrhoai2     0.922     0.912     0.910      0.915      1.000      0.920
HSCrhoai3     0.904     0.906     0.898      0.911      0.920      1.000

```
### Cell 9:
```python
# Q5 support: what can legitimately enter the model for the primary question?
sub = meta[meta['condition'].isin(['aged_control','aged_Ri'])].copy()

print("1) Is `strain` constant? (a constant term cannot be estimated / is aliased)")
print("   values in full metadata:", meta['strain'].unique(), " n_unique =", meta['strain'].nunique())
print("   values in aged subset  :", sub['strain'].unique(), " n_unique =", sub['strain'].nunique())
print("   -> strain is CONSTANT (all C57BL/6): `~ strain + ...` is not estimable;")
print("      it would be a single-level factor, dropped or aliased, never informative.")
print()

print("2) Are any other columns constant or per-sample unique within the aged subset?")
for c in sub.columns:
    nu = sub[c].nunique()
    if nu == 1:
        print("   constant      : %-18s = %s" % (c, sub[c].iloc[0]))
print()

print("3) `rep_number` (the 1/2/3 suffix) is a within-condition counter, not a blocking unit:")
sub['rep_number'] = sub['sample_id'].str.extract(r'(\d)$')[0]
print(sub[['sample_id','condition','rep_number']].to_string(index=False))
print("   condition x rep_number:")
print(pd.crosstab(sub['condition'], sub['rep_number']).to_string())
print("   Every rep_number appears exactly once in each condition, so the term is")
print("   fully crossed but pairs samples that have no documented relationship")
print("   (the description states nothing links an aged control to a particular")
print("   Ri-treated sample). It therefore does not represent a biological unit and")
print("   would only cost 2 residual degrees of freedom (6 samples -> 5 residual).")
print()

print("4) `batch` within the aged subset (undocumented codes; unusable):")
print(pd.crosstab(sub['condition'], sub['batch']).to_string())
print("   -> batch 3 contains ONLY aged_control and batch 2 holds 2 of the 3 aged_Ri;")
print("      the code '1+3' for one young sample has no explanation, and the")
print("      description says the batch structure is unknown and shows no clear")
print("      grouping in the expression data. Conditioning on an undocumented,")
print("      partially confounded code would risk removing the treatment effect;")
print("      it is not a legitimate covariate here.")
print()

print("5) Degrees of freedom / design check for `~ condition` (6 samples):")
design = pd.get_dummies(sub['condition'], drop_first=True).astype(int)
design.insert(0, 'Intercept', 1)
design.index = sub['sample_id']
print(design.to_string())
print("   n = 6, parameters = 2, residual df = 4 -> a simple two-group NB model,")
print("   which is exactly the stated contrast aged_Ri vs aged_control.")

```
### Output 9:
```
1) Is `strain` constant? (a constant term cannot be estimated / is aliased)
   values in full metadata: ['C57BL/6']  n_unique = 1
   values in aged subset  : ['C57BL/6']  n_unique = 1
   -> strain is CONSTANT (all C57BL/6): `~ strain + ...` is not estimable;
      it would be a single-level factor, dropped or aliased, never informative.

2) Are any other columns constant or per-sample unique within the aged subset?
   constant      : time               = >80 weeks old
   constant      : study_id           = GSE233985
   constant      : organism           = Mus musculus
   constant      : tissue             = Bone marrow
   constant      : specimen           = Bone marrow
   constant      : cell_type          = Hemtopoietic stem cells
   constant      : age                = >80 weeks old
   constant      : platform           = GPL21626
   constant      : assay              = RNA-Seq
   constant      : source_file        = GSE233985_series_matrix.txt.gz
   constant      : instrument         = NextSeq 550
   constant      : strain             = C57BL/6

3) `rep_number` (the 1/2/3 suffix) is a within-condition counter, not a blocking unit:
sample_id    condition rep_number
 HSCaged1 aged_control          1
 HSCaged2 aged_control          2
 HSCaged3 aged_control          3
HSCrhoai1      aged_Ri          1
HSCrhoai2      aged_Ri          2
HSCrhoai3      aged_Ri          3
   condition x rep_number:
rep_number    1  2  3
condition            
aged_Ri       1  1  1
aged_control  1  1  1
   Every rep_number appears exactly once in each condition, so the term is
   fully crossed but pairs samples that have no documented relationship
   (the description states nothing links an aged control to a particular
   Ri-treated sample). It therefore does not represent a biological unit and
   would only cost 2 residual degrees of freedom (6 samples -> 5 residual).

4) `batch` within the aged subset (undocumented codes; unusable):
batch         1  2  3
condition            
aged_Ri       1  2  0
aged_control  1  1  1
   -> batch 3 contains ONLY aged_control and batch 2 holds 2 of the 3 aged_Ri;
      the code '1+3' for one young sample has no explanation, and the
      description says the batch structure is unknown and shows no clear
      grouping in the expression data. Conditioning on an undocumented,
      partially confounded code would risk removing the treatment effect;
      it is not a legitimate covariate here.

5) Degrees of freedom / design check for `~ condition` (6 samples):
           Intercept  aged_control
sample_id                         
HSCaged1           1             1
HSCaged2           1             1
HSCaged3           1             1
HSCrhoai1          1             0
HSCrhoai2          1             0
HSCrhoai3          1             0
   n = 6, parameters = 2, residual df = 4 -> a simple two-group NB model,
   which is exactly the stated contrast aged_Ri vs aged_control.

```