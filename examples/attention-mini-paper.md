# Scaled Dot-Product Attention: A Mini Learning Paper

## Abstract

Attention maps a query and a set of key-value pairs to an output. The output is a weighted sum of the values, where each weight measures the compatibility between the query and a key. This short paper explains the scaled dot-product variant and the reason for its normalization term.

## 1 Introduction

Recurrent models process tokens sequentially, which limits parallelism. An attention layer instead compares token representations directly. Self-attention uses queries, keys, and values derived from the same sequence, while cross-attention obtains keys and values from another sequence.

## 2 Scaled Dot-Product Attention

Given query matrix Q, key matrix K, and value matrix V, attention is computed as softmax(QK^T / sqrt(d_k))V. The dot products express similarity between queries and keys. Softmax turns these scores into non-negative weights whose rows sum to one.

For large key dimension d_k, unscaled dot products can grow in magnitude. Very large inputs push softmax into regions with extremely small gradients. Dividing by sqrt(d_k) controls the variance of the dot products and reduces this saturation effect.

## 3 Multi-Head Attention

Multi-head attention projects queries, keys, and values into several learned subspaces. Each head can focus on a different relation. The head outputs are concatenated and projected again. More heads do not automatically guarantee better results because each head receives a smaller representation when total model width is fixed.

## 4 Limitations

Full self-attention compares every token pair and therefore has quadratic time and memory complexity in sequence length. Long sequences may require sparse, local, or approximate attention. Attention weights should not automatically be treated as faithful explanations of model decisions.

## 5 Conclusion

Scaled dot-product attention enables parallel interaction between tokens. Its scaling term stabilizes softmax, while multiple heads allow diverse relation patterns. The method remains expensive for very long sequences and its weights require careful interpretation.
