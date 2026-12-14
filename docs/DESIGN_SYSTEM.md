# SCOPEX — Design System

A purpose-built security workstation aesthetic: calm, dense, technical, trustworthy. Not a generic AI-generated SaaS dashboard. Every visual element earns its place; decoration is replaced by function.

## 1. Principles

1. **God is in the data, not the decoration.** No hero illustrations, no meaningless charts, no "stats cards" that say nothing.
2. **Density with rhythm.** Tables and panels pack information but use deliberate spacing and alignment so the eye can scan.
3. **Provenance is visible.** Evidence and findings show origin, timestamp and verification state inline.
4. **States are designed.** Empty, loading, error, partial, success states are first-class, never afterthoughts.
5. **Restrained color.** Color communicates meaning (severity, status) rather than branding noise.
6. **Technical credibility.** Monospace for identifiers, hashes, versions, scopes; clear hierarchy in labels.

## 2. Color foundation

Graphite/slate base with restrained teal accent and meaningful warning colors. Define as CSS custom properties (design tokens); components reference tokens only.

| Token | Role | Guidance |
| --- | --- | --- |
| `--bg-0` | App background | Deep graphite/slate. |
| `--bg-1` | Panel/surface | Slightly raised. |
| `--bg-2` | Elevated/selected surface | Inputs, hover rows. |
| `--border-subtle` / `--border-strong` | Dividers, frames | Low contrast, structural. |
| `--text-primary` | Main text | High contrast, warm-neutral off-white. |
| `--text-secondary` | Labels, metadata | Muted. |
| `--text-tertiary` | Hints, disabled | Lowest contrast still legible. |
| `--accent` | Teal — primary action/selection | Restrained; not everywhere. |
| `--accent-muted` | Teal wash for selected rows/focus | Low saturation. |
| `--severity-critical` … `--severity-info` | Finding severity ramp | Red→orange→yellow→blue→gray. Meaning only. |
| `--status-success` / `--status-warning` / `--status-error` | Run/verification states | Distinct from severity. |

Rules:
- Accessibility: maintain WCAG AA contrast for text; verify severity colors against background and never rely on color alone (pair with label/icon).
- Accent teal is for action and selection, not large fills.

## 3. Typography

- **UI sans:** a clean, high-legibility system/user-interface face; strong weights at multiple sizes.
- **Monospace:** for hashes, IDs, host/IP, CIDR scopes, versions, code, evidence references.
- Scale: a compact type ramp (e.g., 12 / 13 / 14 / 16 / 20 / 24). Body at 13–14px for density.
- Numerals tabular in tables and timestamps.

## 4. Spacing & layout

- 4px base spacing scale (4/8/12/16/24/32).
- Fixed navigation rail + content workspace. Tables use consistent row height and column alignment.
- Panels: subtle borders, minimal shadow; hierarchy via background layers and borders, not big drop shadows.

## 5. Core components

- **Nav rail:** Assessments, Runs, Evidence Vault, Findings, Reports, System/Audit. Compact, icon+label.
- **Data table:** dense, sortable, filterable, sticky header, row selection, inline severity chip, keyboard navigable. TanStack Table.
- **Findings table:** severity, title, target, confidence, status, evidence count; expandable row → detail with evidence refs.
- **Evidence timeline:** chronological list of evidence artifacts with origin, hash (truncated, copyable), verification badge; expandable technical inspection panel (raw metadata, hash, parse result).
- **Expandable technical panels:** show raw structured output with monospace, collapsible JSON/XML sections.
- **Scope editor:** add hosts/CIDRs/URLs, mark exclusions, clear validation feedback; shows authoritative backend acceptance.
- **Run monitor:** status, progress, per-check results, stop controls; live but unobtrusive.
- **Authorization gate:** explicit acknowledgement before an assessment is usable.
- **Global stop:** persistent, reachable control; confirms before stopping all runs.
- **Severity/status chips:** labeled, not color-only.

## 6. Required states

For every data surface define:
- **Empty:** explains what goes here and the next action (not a blank panel).
- **Loading:** skeleton rows/panels, no layout shift.
- **Error:** plain-language cause + retry; never a raw stack trace.
- **Partial:** shows what succeeded and clearly marks what failed.
- **Success:** confirms outcome and next step (e.g., "Evidence verified", "Report generated").

## 7. Interaction

- Functional, not decorative: filters, sorting, selection, expansion, copy-hash, verify, re-run, export all work.
- Keyboard support for tables, dialogs, and primary actions.
- Destructive/dangerous actions (stop all, delete assessment) require confirmation and are styled as warnings.
- Optimistic UI only where safe; run/verification states are server-authoritative.

## 8. Content & tone

- Precise, professional, non-hyped. Avoid marketing language and emoji.
- Always show scope and authorization context near actions that touch targets.
- Copy is specific: "3 findings, 1 critical" not "Insights available".

## 9. Anti-patterns (explicitly avoid)

- Large gradient hero banners, floating 3D shapes, generic KPI stat cards.
- Gratuitous charts; any chart must answer a concrete question.
- Excessive rounded corners and pastel palettes.
- Icon-only controls without labels or tooltips.
- Color as the only signal for severity or status.
