"""Resolution arithmetic and supporting bounds shared by web, CLI, and tests."""

import math


def resolution_a(m, alpha, w=1.0):
    """Corollary A: m >= ceil(1/(alpha * w_a)) - 1 for rejection."""
    if w <= 0:
        return math.inf
    return math.ceil(1.0 / (alpha * w)) - 1


def resolution_b(m, alpha):
    """Corollary B: m >= ceil(1/alpha) - 1 for rejection."""
    return math.ceil(1.0 / alpha) - 1


def harmonic(k):
    """H_k = sum_{i=1}^k 1/i (the H_K of Proposition 4.8)."""
    k = int(k)
    if k <= 0:
        return 0.0
    return math.fsum(1.0 / i for i in range(1, k + 1))


def simes_level(alpha, k_actions, corrected=True):
    """Level of the Simes region: alpha under independence (or PRDS),
    alpha/H_K under exchangeability alone (Proposition 4.8(ii))."""
    return alpha / harmonic(k_actions) if corrected else alpha


def simes_threshold(alpha, k_actions, rank, corrected=True):
    """Threshold of the Simes region at ordered rank k: level * k / K."""
    return simes_level(alpha, k_actions, corrected) * rank / int(k_actions)


def resolution_simes(alpha, k_actions, corrected=True):
    """Proposition 4.8(iii): with perfectly dependent ranks the whole region
    collapses to one threshold (alpha, or alpha/H_K when corrected), so
    rejection needs m >= ceil(1/level) - 1."""
    return math.ceil(1.0 / simes_level(alpha, k_actions, corrected)) - 1


def simes_first_viable_step(m, alpha, k_actions, corrected=True):
    """Smallest ordered rank k whose Simes threshold reaches the grid floor
    1/(m+1); None when the region is empty at this m."""
    floor = 1.0 / (m + 1.0)
    for k in range(1, int(k_actions) + 1):
        if simes_threshold(alpha, k_actions, k, corrected) >= floor:
            return k
    return None


def max_equal_actions(m, alpha, n_actions):
    """Largest k <= n_actions such that equal weights 1/k over k actions are
    resolvable at (m, alpha): need m >= ceil(k/alpha) - 1."""
    if alpha <= 0 or n_actions <= 0:
        return 0
    return max(0, min(n_actions, int(math.floor(alpha * (m + 1)))))


def wilson_interval(successes, n, z=1.959963984540054):
    """Two-sided Wilson score interval for a binomial proportion."""
    if n <= 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def paired_difference_ci(a_alerts, b_alerts):
    """Matched-document paired power/FPR difference with a one-sided 95%
    lower bound from the paired Wald interval."""
    a = [int(x) for x in a_alerts]
    b = [int(x) for x in b_alerts]
    if len(a) == 0 or len(a) != len(b):
        raise ValueError("paired inputs must be non-empty and equal length")
    n = len(a)
    d = [x - y for x, y in zip(a, b)]
    diff = sum(d) / n
    if n == 1:
        se = 0.0
    else:
        mean = diff
        var = sum((x - mean) ** 2 for x in d) / (n - 1)
        se = math.sqrt(var) / math.sqrt(n)
    return {"n": n, "diff": diff, "se": se, "lower_95": diff - 1.644854 * se}


def audit_zero_events(alpha, gamma=0.05):
    """Smallest N0 with N0 > log(gamma)/log(1-alpha) for a zero-event audit."""
    if not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1)")
    if not 0 < gamma < 1:
        raise ValueError("gamma must be in (0, 1)")
    return math.floor(math.log(gamma) / math.log(1.0 - alpha)) + 1


def reference_tail_size(alpha):
    """Development reference-set size on the order of 10/alpha points."""
    if not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1)")
    return math.ceil(10.0 / alpha)


def reference_uniformity_size(eps=0.01, eta=0.05):
    """DKW uniformity size ceil(log(2/eta)/(2 eps^2))."""
    if not 0 < eps < 1 or not 0 < eta < 1:
        raise ValueError("eps and eta must be in (0, 1)")
    return math.ceil(math.log(2.0 / eta) / (2.0 * eps * eps))


# ---------------------------------------------------------------------------
# Mondrian / group-conditional conformal calibration
# ---------------------------------------------------------------------------

DEFAULT_LENGTH_EDGES = (128, 512)


def length_stratum(text, edges=DEFAULT_LENGTH_EDGES):
    """Word-count stratum used by the opt-in Mondrian calibration.

    Strata are ``<= edges[0]``, ``(edges[0], edges[1]]``, and
    ``> edges[1]``.  A stratum label must be fixed from the document before
    scoring; using the detector score itself would invalidate the split.
    """
    edges = tuple(int(edge) for edge in edges)
    if any(left >= right for left, right in zip(edges, edges[1:])):
        raise ValueError("stratum edges must be strictly increasing")
    words = len(str(text).split())
    for index, edge in enumerate(edges):
        if words <= edge:
            return index
    return len(edges)


def mondrian_conformal_p(
    cal_scores,
    test_score,
    cal_strata,
    test_stratum,
    *,
    min_stratum=1,
):
    """Conservative upper-tail conformal p-value within a stratum.

    Implements the score-group form of Mondrian conformal calibration:
    ``p = (1 + #{calibration scores in the test stratum >= test_score}) /
    (m_stratum + 1)``.  If the stratum has fewer than ``min_stratum``
    calibration scores, the calculation falls back to the pooled calibration
    set and reports that fallback, rather than emitting an uninformative
    ``1/(m_stratum + 1)`` grid.

    Returns ``(p, m_used, fallback)``.  The p-value is conservative under the
    usual exchangeability assumption within the stratum (the Mondrian
    coverage theorem in PaperLib); the fallback is a pooled marginal
    statement, not a group-conditional one.
    """
    scores = list(cal_scores)
    strata = list(cal_strata)
    if len(scores) != len(strata):
        raise ValueError("calibration scores and strata must align")
    if min_stratum < 1:
        raise ValueError("min_stratum must be at least one")
    if not math.isfinite(float(test_score)):
        return 1.0, 0, True

    subset = [score for score, group in zip(scores, strata) if group == test_stratum]
    fallback = len(subset) < int(min_stratum)
    if fallback:
        subset = scores
    if not subset:
        return 1.0, 0, True
    hits = sum(1 for score in subset if score >= test_score)
    return (1.0 + hits) / (len(subset) + 1.0), len(subset), fallback
