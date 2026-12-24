# OER polarization analysis demo

Version 0.1 — a **synthetic-only** Python 3.10+ command-line prototype; no pip installation required. It is explicitly not validated for real research data.

## Input and outputs

- CSV headers must be exactly `potential_V,current_A` (V and A, respectively). Anodic current is positive. No guessed units, smoothing, sorting or automatic data conversion.
- All values are invented for software testing. They are not a real catalyst measurement.
- Use one monotone LSV branch from a known export convention. Do not use an arbitrary entire multi-cycle CV as an OER polarization curve.
- Specify the geometric electrode area (cm²), input potential reference, target current density (mA/cm²), and whether input potentials already have iR correction.
- For `SHE-offset`, supply the actual reference-to-SHE offset (V) and pH. The demo assumes a nominal 25 °C RHE conversion. No universal Ag/AgCl number is assumed, as fill solution and calibration matter.
- The optional additional correction uses a specified constant uncompensated resistance (Ω) and fraction (0 to 1). The default is no additional correction. Already corrected input cannot be corrected again here.
- The default OER equilibrium benchmark is the conventional approximate 1.23 V vs RHE. It can be changed explicitly; temperature, gas activity, electrolyte conditions and the measurement protocol affect interpretation.
- A target is reported only for a unique exact observation or linear interpolation between adjacent acquisitions. Missing targets and multiple crossings are reported without extrapolation or an arbitrary selection.

## Formula specification

- `E_RHE = E_input + E_reference_vs_SHE + 0.05916*pH` at nominal 25 °C for reference-scale input, or simply `E_input` for RHE-scale input.
- `j_mA_cm2 = 1000*I_A/area_cm2`
- `E_after = E_RHE - fraction*I_A*Ru_ohm` (additional signed correction, no use of current density in place of total current).
- `eta_mV = 1000*(E_after - equilibrium_V)`

This arithmetic does not validate a real iR correction protocol. Dynamic/partially compensated LSVs can require more care, including separating faradaic contributions and matching the resistance to measurement conditions. Do not make a physical correction merely because the software permits it. In particular do not apply this blindly to CV or use catalyst/film resistance in place of solution uncompensated resistance.

Reference reading (formula convention and limitations):
- RSC J. Mater. Chem. A supporting information, section SI-3: https://www.rsc.org/suppdata/d5/ta/d5ta08482b/d5ta08482b1.pdf
- ACS, "Navigating the Electrochemical Characterization Methods for Supported Catalysts": https://pubs.acs.org/accacs/article/14/16/11949/406508/Design-and-Impact-Navigating-the-Electrochemical
- ACS Energy Letters viewpoint (Zheng et al., 2023), iR compensation considerations: https://www.thezhenggroup.com/downloads/zheng-2023-ir-compensation-for-electrocatalysis-studies-considerations-and-recommendations.pdf

## Example

From the `oer-demo` directory, run a single command (replace `python` with `python3` or `py -3` if appropriate):

```sh
python oer.py sample.csv output --area-cm2 0.2 --reference SHE-offset --ph 1 --ref-vs-she-v 0.2 --input-ir-state uncorrected --ru-ohm 10 --ir-fraction 0.5 --target 10
```

The sample uses an invented reference offset, pH, area and resistance. The 50% fraction is illustrative, not recommended as an experimental setting.

Output files: `processed.csv` (raw input columns plus calculated values), `summary.json` (all parameters, target status and value), and `lsv.svg` (before/after additional iR correction, in acquisition order). An existing output directory is refused. Raw data is never overwritten.

Run test suite: `python -m unittest -v` from this directory.

## Review

The independent review request is in [REVIEW_TASK.md](REVIEW_TASK.md). Until that review and real measurement-specific validation are done, this demo must remain a synthetic-data test.
