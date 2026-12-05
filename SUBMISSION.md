# Problem: Deterministic High-Throughput Bond Pricing Engine

Candidate Name: **Tejashri Choudhary**  
Institution: **Vellore Instutute of Technology** 
Roll Identifier: **23BAI11279**
## 1. Problem Definition

The system values fixed-rate bonds from market data and a term sheet without hidden floating-point variation. It must construct coupon/stub cash flows, honor day-count and weekend business-day rules, calculate clean/dirty prices and interest-rate sensitivity, and optionally translate price into demand under a declared elasticity model.

## 2. Solution Approach with use case

1. A caller submits independent JSONL valuation requests with decimal strings.
2. The parser validates dates, finite amounts, frequency, and market shape.
3. The schedule service builds backwards from maturity (or forward after an explicit first coupon), then creates coupon and redemption flows.
4. The pricing service discounts future flows and returns clean/dirty price, accrued interest, duration, convexity, DV01, and optional quantity.

The CLI is deliberately batch-first: it streams records rather than retaining a portfolio. Decimal costs more than float, but it removes platform-dependent binary rounding from financially material results. Weekend-only calendars keep the core reproducible; a holiday-calendar adapter is the clear production extension point.

## 3. User Interface Design

The interface is JSONL for simple pipes, queues, and batch jobs. One canonical JSON response is emitted per valid request; invalid records report a line-specific stderr error while unrelated work continues. `make run` executes the supplied sample.

## 4. System Architecture & Technical Approach

Modules isolate parsing (`io`), market/term-sheet models, conventions, scheduling, pricing, and CLI transport. For each future cash flow \(i\), the engine computes its time from settlement \(t_i\), its discount factor \(DF_i\), and its present value \(PV_i\):

$$
PV_i = CF_i \times DF_i
$$

The dirty price is the sum of the present values of all future coupon and redemption flows:

$$
P_{dirty} = \sum_{i=1}^{n} CF_i \times DF_i
$$

For a flat yield \(y\) with coupon frequency \(f\), periodic compounding is:

$$
DF_i = \left(1 + \frac{y}{f}\right)^{-f t_i}
$$

For a zero curve with continuously compounded interpolated zero rate \(r(t_i)\):

$$
DF_i = e^{-r(t_i)t_i}
$$

Accrued interest is the current coupon multiplied by elapsed accrual fraction; clean price removes that seller-owned accrued coupon:

$$
AI = C_{period} \times \frac{\alpha_{elapsed}}{\alpha_{period}}, \qquad P_{clean} = P_{dirty} - AI
$$

Macaulay duration and convexity are PV-weighted time moments. Modified duration and DV01 are reported for periodic flat-yield pricing:

$$
D_{Mac} = \frac{\sum_{i=1}^{n} t_i PV_i}{P_{dirty}}, \qquad
D_{Mod} = \frac{D_{Mac}}{1 + y/f}, \qquad
DV01 = P_{dirty} \times D_{Mod} \times 10^{-4}
$$

$$
Convexity = \frac{\sum_{i=1}^{n} t_i^2 PV_i}{P_{dirty}}
$$

The optional demand component uses a constant own-price-elasticity model:

$$
Q(P) = Q_0 \left(\frac{P_{dirty}}{P_0}\right)^{\epsilon}
$$

where \(Q_0\) is baseline quantity, \(P_0\) is reference price, and \(\epsilon\) is own-price elasticity.

## 5. Invariants, Concurrency & Edge Conditions

The engine guarantees one redemption, ordered coupon dates, `dirty = clean + accrued` at 40-digit Decimal precision, deterministic serialization, and no discounting of past cash flows. Tests target zero-coupon closed-form parity, yield-price monotonicity, curve interpolation/extrapolation, invalid discount bases, coupon-date accrual, stub schedules, negative-elasticity behavior, and byte-identical parallel output. Requests have no shared mutable state; process workers preserve input order.

## 6. Empirical Benchmarks & Performance Metrics

On the supplied two-record sample, `make run` completes in under one second on a local Apple Silicon developer machine (Python 3.14 compatibility run; production target is pinned Python 3.12.8). Thirteen invariant and CLI tests complete in approximately 0.33 seconds, including process-startup parity verification. These are smoke benchmarks, not a claim of production throughput; benchmark a target portfolio and hardware before setting an SLA.

## 7. Trade-Off Analysis & Scalability Limits

Decimal precision and pure-Python date work favor auditability over maximum per-core throughput. At 10x portfolio scale, schedule regeneration and Decimal exponentiation dominate. Remedy: cache immutable schedules by term-sheet hash, partition JSONL by bond, and use a compiled deterministic numeric kernel only after validating identical rounding behavior. Holiday calendars, callable/amortizing legs, and credit spreads require explicit additional conventions.

## 8. AI Assistance Audit Log

OpenAI Codex (GPT-5) assisted construction. An early generated serializer applied fixed-decimal formatting to every result field, including `bond_id`, causing the runtime error “Unknown format code 'f' for object of type 'str'.” I diagnosed it through the sample CLI run and restricted formatting to `Decimal` values. The original tests also assumed external `pytest`; I replaced them with standard-library `unittest` to retain zero dependency resolution.
