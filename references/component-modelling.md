# Component modelling plan for Retake’s five hardware instruments

**Status — proposed implementation.** This is a work plan for pure Blood DSP. No hardware measurements or accuracy results are claimed. Paths marked *new* are proposed files. Keep the existing sounds available throughout development.

Start with the Prophet-5 filter pair. The current two revisions share a solver, so this is a useful test of whether modelling the actual circuits improves predictions across drive, cutoff and resonance. Build the first comparison before generalising the solver library.

| Order | Retake engine | First deliverable | Decisive experiment |
|---|---|---|---|
| 1 | [Prophet-X 5](#1-prophet-x-5) | Two independently documented filter networks | Predict the change in resonance and harmonics when input level rises on each revision |
| 2 | [JUNO-X 60](#2-juno-x-60) | Clocked stereo chorus | Recover delay, phase and bandwidth over an entire modulation cycle |
| 3 | [MOOGX D](#3-moogx-d) | Mixer driving a loaded ladder | Predict overload with multiple oscillators and external feedback |
| 4 | [HammondX B-3](#4-hammondx-b-3) | Separately testable organ, preamp and cabinet | Distinguish electrical distortion from rotor and room effects |
| 5 | [DXXX](#5-dxxx) | Original DX7 operator and output vector tests | Reproduce integer results before comparing analogue audio |

The order reflects implementation dependencies and expected value. Collect reference data for all five early. A missing board drawing or reference unit limits the claim for that block and need not delay the other instruments.

## What counts as a truthful model

Use the following labels **per block** in the design notes and test reports. A single instrument may have several labels.

| Label | Required evidence |
|---|---|
| Circuit-derived | Identified board revision, annotated nodes, part values, device equations, bias conditions and a reproducible circuit comparison |
| Measured equivalent | Measured input/output behaviour across operating points, a fitted model and independent validation. Use for opaque IC internals and acoustics |
| Digital reconstruction | Documented clock, word widths, state transitions and rounding. Report exactly which vectors agree |
| Approximation | An explicit assumption or perceptual substitute with a known test that could disprove it |
| Hardware-validated | Additional qualification for a named specimen, operating range and measured error. Requires held-out comparisons |

A schematic establishes connections. It rarely gives the transfer curves of every chip, the trim settings of a particular unit or the effects of ageing. Never infer transistor-level accuracy from a part number. Record component substitutions, board changes and uncertain values. Treat software emulations as comparison points only.

### Reference package for each revision

Create *new* `references/hardware/<engine>/<revision>/` with these files.

- `sources.md` lists the manual edition, drawing number, page, board identifiers, component designators, discrepancies and open questions. Link to source documents. Record what each source actually supports.
- `nodes.csv` records node name, reference ground, units, DC bias, input and output impedance, signal range, probe location and matching Blood trace. Define the conversion between volts and Retake samples at one boundary.
- `parts.csv` records designator, device, nominal value, measured value if available, tolerance, temperature, provenance and whether a parameter is fixed or fitted.
- `captures.json` indexes reference files by checksum, unit ID, revision, tuning, patch settings, stimulus, controller timing, sample rate, interface gain, load, warm-up, repeats and calibration or validation split. Keep raw recordings outside Git unless redistribution is cleared.
- `validation.md` records the baseline, candidate commit, fixtures, error distributions, performance, failed cases and unresolved assumptions. Include representative plots and the commands that produced them.

Use generated test signals and original diagnostic patches. Record direct outputs with effects bypassed when possible. Calibrate interface gain and latency with a loopback. Keep unnormalised captures for gain tests. Record at least three repeats per setting and repeat on another day. Reserve whole control settings and, if available, another specimen for validation. Obtain internal measurements from qualified technicians. Use external measurements when internal access is unavailable and mark hidden nodes as predictions.

## Shared implementation

### A. Freeze the existing behaviour

1. Inventory the five public `Patch` types, preset constructors, built-in IDs, mono flags and emitted traces in [builtins.blood](../instruments/builtins.blood) and [the current tests](../instruments/instruments_tests.blood). Record stable fixture inputs including seed, pitch, velocity, gain, gate, controls, glide and frame cap.
2. Render current presets in release mode. Store reference summaries and same-build sample hashes for legacy regression. Include soft and loud notes, short gates, sustained chords and release tails. Keep the unprocessed signal available before limiting.
3. Add a separate, opt-in entry point per engine such as `play_model(t, patch, profile)`. Keep `play(t, patch)` and existing IDs unchanged. Profiles identify a board revision, trim set, unit seed and model version. Keep experimental profiles out of the default picker until reviewed.
4. Separate the hardware signal path from Retake gain, panning, stereo widening, safety limiting and tail fades. Expose both raw and hosted outputs in tests. Report limiter activity. A limiter must never conceal solver divergence.

### B. Build only the circuit tools a block needs

Add *new* files in the existing `retake.instruments` package. Reuse [common.blood](../instruments/common.blood) only after testing the helper against the required bandwidth and gain.

| Proposed file | Responsibility | First test |
|---|---|---|
| `circuit_devices.blood` | Resistor currents, capacitor history, junction and differential-pair currents, analytic derivatives | Compare current and slope against hand calculations and finite differences around the bias point |
| `circuit_solver.blood` | Fixed-size residuals, Jacobian solve, damped iteration, convergence counters | RC step, loaded two-pole network and a biased nonlinear stage |
| `circuit_rates.blood` | Interpolation, decimation, event timing and latency accounting | Impulse latency, passband ripple, image rejection and split-block continuity |
| `circuit_tests.blood` | Shared numerical checks, signal generators and measurement helpers | Independently calculated sine gain, harmonic levels, envelope times and phase |

For each network, draw the node graph and write Kirchhoff current balances in SI units. Solve the DC operating point before the first sample. Verify quiescent currents and headroom against the schematic and the offline reference. Initialise capacitor voltages from that solution.

For a capacitor with voltage `v` and current positive into its positive terminal, a trapezoidal companion at step `h` uses `i[n] = (2C/h)(v[n] − v[n−1]) − i[n−1]`. Include its conductance in the Jacobian. A differential pair can start with `I_tail × tanh(V_diff / (2 n V_T))` where justified. Derive degeneration, loading and current limits from the circuit. Document any reduction from the full network.

At each internal sample, evaluate the inputs and controls, predict the node voltages from the previous solution, solve the coupled residual and commit history only on convergence. Scale voltage and current residuals separately. Start with eight Newton iterations, damping if the residual increases, then retry with two half-steps from the saved state. Record retries and failures. On persistent failure restore the last finite state and fade safely. Fail the fixture and retain the offending input. No silent state resets.

Compare against an independently built offline circuit simulation, for example a SPICE netlist with the same bias, source and load. Run step-size convergence tests on that reference too. Where chip internals are unknown, a shared behavioural macro-model only checks numerical agreement. It cannot validate the assumed chip physics.

Start at 2×, 4× and 8× internal rates for nonlinear blocks. Compare with a higher-rate converged reference after latency alignment. Choose the lowest rate that passes the tests. Keep nonlinear feedback inside one rate domain. Avoid an accidental one-sample delay around a loop. Use fixed-size state and preallocated buffers in sample loops. Benchmark specialised reductions against the more expensive reference solver.

### C. Respect Retake’s rendering contract

[render_lane_rings](../engine/render.blood) calls `Kit.play` separately for each hit, applies controls, then fades and sums the result. [Reach checks](../checks/reach.blood) rely on isolation between events. [Prepared keys](../engine/prepare.blood) also render independently. This affects the architecture as much as the circuit equations.

**First release — isolated triggers.** Keep state local to a call. Share voice buses within a chord. Derive component variation from a unit seed, physical voice index and component ID. Use the event seed only for event-specific variation such as contact timing. Keep noise streams independent so enabling one block cannot detune another. Document where a trigger restarts a free-running device. Never accumulate history in a global variable.

**Separate follow-up — continuous instruments.** Before claiming continuous performance fidelity, prototype an explicit lane processor with ordered note-on, note-off and controller events, stable voice allocation, persistent buses and serialisable state. Decide how to group sounds that share a physical instrument. Replay from a known reset or a checkpoint on seek. Include held keys, oscillator phases, clock fractions, filter history, random state and effect tails in checkpoints.

- Keep isolated dry notes for ordinary moment edits. A shared linear effect can run downstream where routing permits. A nonlinear shared bus or shared key logic requires the actual combined signal or event stream.
- Define and test the audible dependency interval for edits. If it exceeds the authorised reach, leave continuous mode off for that edit. Preserve the existing reach checks. Test unrelated lanes and earlier samples for exact equality.
- For prepared playback, compare a prepared key with the equivalent isolated render. A precalculated key cannot capture shared voice stealing or a changing rotor. Label that preview explicitly until it uses the same stateful processor.
- Test full rendering against random block sizes, seeks and checkpoint replay. Include model version and calibration identity in cache invalidation. Verify changes rebuild both prepared and rendered audio.
- Preserve the [instrument contract](instrument-guide.md), including 48 kHz stereo, deterministic seeds, per-key velocity, named traces and `max_frames`. A capped instrument render must equal the corresponding full prefix before the lane fade. Avoid applying a controller twice in the instrument and host.

## 1. Prophet-X 5

**Current code.** [prophetx.blood](../instruments/prophetx.blood) uses one `ProphetFilter.tick` implementation. `ProphetFilter.new` changes drive, asymmetry, feedback, compensation and scaling by revision. `ProphetVcoPair.tick` already handles fractional hard sync. Preserve those tests as a baseline.

**Evidence.** Start with the [Sequential Rev 3 service manual](https://seriescircuits.com/wp-content/uploads/2023/12/Sequential-Circuits-Prophet-5-Rev-3-Service-Manual.pdf). Obtain the matching Rev 2 voice-board drawing and parts list before assigning Rev 2 device values. Record the exact subrevision. Do not copy the Rev 3 oscillator and envelope assumptions into Rev 2.

1. **Map both voice cards.** Trace oscillator outputs, mixer resistors, filter input, each accessible pole, resonance return, control-current conversion, VCA and output load. Identify which nodes lie inside the IC. Record panel-to-CV transfer at minimum, quarter points and maximum. Measure pitch tracking and cutoff separately.
2. **Build the filter bench.** Add *new* `prophetx_filters.blood` with independent SSM2040 and CEM3320 network descriptions. Feed both from the same characterised source. Derive stage capacitances, transconductance versus control current, input compliance, saturation and feedback loading independently. Share mathematical primitives where the drawings support it. Solve instantaneous feedback together with the stages.
3. **Calibrate in order.** Fit low-level pole spacing and cutoff first, then resonance return and oscillation threshold, then large-signal compression and asymmetry. Remove existing bass compensation from the reference path unless the network or measurements support it. Freeze each parameter group before fitting the next.
4. **Complete each voice card.** Model the revision-specific oscillator timing and waveform converters, reset pulse width and sync recovery. Route Osc B and the filter envelope through the measured Poly-Mod summing nodes. Implement envelope charge, discharge, sustain and retrigger from the actual control IC and external parts. Include the VCA and card summing load. Keep voice trims fixed across notes.
5. **Verify interactions.** Compare isolated saw, two detuned saws, hard sync at non-integer ratios, audio-rate cutoff modulation and simultaneous voices. Use `warm_rev2_strings`, `cem3320_pluck`, `sync_lead` and `poly_mod_bell` for musical checks after the bench tests.

**Exit test.** Sweep five cutoff positions, five resonance positions and three input levels per revision. Plot small-signal gain, resonance peak, second through fifth harmonics and onset of oscillation. Hold back intermediate input levels and one Poly-Mod depth. Require the candidate to improve held-out predictions for each revision independently. If Rev 2 evidence is missing, release only the verified Rev 3 profile.

## 2. JUNO-X 60

**Current code.** [junox.blood](../instruments/junox.blood) has a nonlinear OTA solver. `JunoChorus.tick` writes two delay lines and reads them with Hermite interpolation after computing complementary delay times. The chorus is instantiated inside `play`. Start there.

**Evidence.** Use the [Roland Juno-60 service notes](https://notebook.zoeblade.com/Downloads/Documentation/Roland/Juno-60_service_notes.pdf), especially the chorus board, voice circuitry and adjustment procedure. Cross-check the fitted BBD and clock driver against their data sheets. Establish how the selected board handles both chorus buttons pressed.

1. **Measure the dry and wet paths.** Record bypass, I, II and simultaneous selection at identical gain. Measure wet polarity, channel balance, modulation period, clock extrema, input bias, pre-emphasis, filtering, de-emphasis and final summing. Recover instantaneous delay with repeated impulses or a low-level probe signal.
2. **Implement a clocked reference.** In *new* `junox_bbd.blood`, integrate clock phase continuously and process every clock edge within each host sample. Interpolate the band-limited input at the edge time. Transfer charge according to the documented two-phase sequence. Derive delay from stage and transfer counts. Test a fixed clock before adding modulation to catch factor-of-two errors.
3. **Model the surrounding electronics.** Solve the input and reconstruction networks with their actual loads. Add finite transfer efficiency, bias-dependent clipping, feedthrough and noise only where measurable. Keep a clean test mode. Compare a compact event-driven delay implementation against the explicit transfer model at steady and swept clocks.
4. **Revisit the voice.** Verify the HPF placement and all switch positions against the board. Derive the DCO reset timing, ramp-current compensation, pulse comparator and sub-divider. Characterise the IR3109 control law, resonance loop and clipping. Validate the IR3R01 envelope separately from the VCA gate path.
5. **Check the shared bus.** Run the chorus once after the chord sum. For continuous mode, test staggered notes across a modulation cycle and a sustained note during a mode change. Preserve stereo phase through mute and seek. Expose a mixer version only after the instrument path passes.

**Exit test.** Compare left and right delay trajectories, wet spectra at clock extremes, mono fold-down, stereo correlation, bypass gain and quiet-input noise. Test sustained saw, PWM, clicks and `dreamy_pad`. A static delay match alone cannot pass the modulated case.

## 3. MOOGX D

**Current code.** [moogx.blood](../instruments/moogx.blood) already runs a four-stage Newton solve in `MoogLadder.tick_sub`. The mixer in `play` uses biased ADAA tanh and a filtered feedback term. Establish the electrical behaviour feeding the ladder before changing the ladder solver.

**Evidence.** Use the [Minimoog Model D service manual](https://www.synfo.nl/servicemanuals/Moog/MINIMOOG-D_SERVICE_MANUAL.pdf). Select one board set and serial range. Check oscillator-board revisions, supply rails, trimmers and the actual external-input connection. The `cp3` variable name does not establish that the modular CP3 mixer is the correct schematic.

1. **Fix signal levels.** Trace the oscillator, noise and external input paths through their volume pots and summing network to the ladder. Measure source resistance, pot taper, gain, DC operating point and soft clipping in both polarities. Characterise one source, then two coherent sources, then a detuned pair.
2. **Replace the mixer approximation.** Add *new* `moogx_frontend.blood`. Stamp the selected board’s transistor stages, bias resistors and coupling capacitors. Include the ladder input load. Compare DC bias, input impedance, transfer curves and overload recovery against the offline network. Fit device spread only after the nominal circuit works.
3. **Audit the ladder.** Map each existing state to a physical capacitor voltage. Derive differential currents from bias current and temperature. Verify stage loading, cutoff tracking, emphasis return polarity and output loading. Compare the existing reduced solver with a coupled reference at high drive and near self-oscillation. Keep the reduced solver where its error meets the budget.
4. **Close the external loop.** Identify the specific output jack, external-input gain, attenuation and coupling for the chosen patch. Model the VCA and return path together. Distinguish this optional connection from an unpatched instrument. Test loop opening, gain sweep, recovery after saturation and silence with no input. Preserve the legacy overload preset separately.
5. **Finish articulation.** Reconstruct waveform reset and shaping, including oscillator 3 in low-frequency mode. Map oscillator and noise modulation to their physical destinations. Derive both contours’ capacitor trajectories, retrigger from partial charge, sustain and decay-switch behaviour. Test legato and key priority in continuous mode.

**Exit test.** At matched input voltage compare gain compression, even and odd harmonics, two-tone intermodulation, bass loss with emphasis, self-oscillation pitch and decay after a loud burst. Use `sub_bass_1971`, `cp3_overload_growl` and `filter_fm_bell` to check the full path. Reject a fit that matches overload by changing clean-note tuning or output gain.

## 4. HammondX B-3

**Current code.** [hammondx.blood](../instruments/hammondx.blood) aggregates 91 wheel slots within a trigger. `ScannerVibrato`, `TubePreamp` and `Leslie` provide the motion and colour. `TubePreamp.core` uses saturation curves and an envelope for sag. The trigger has a fixed 60 ms tail. Measure how much decay this removes.

**Evidence.** Use the [Hammond B-3/C-3 service material](https://www.hammondtoday.com/wp-content/uploads/2015/12/Hammond%20B3C3.pdf#page=71) for the AO-28 and the [Leslie amplifier drawing index](https://www.captain-foldback.com/Leslie_sub/leslie_schematics.htm) for the speaker system. Start with one documented B-3 and one Leslie 122 configuration. Track the 147 as a separate input and amplifier configuration. Keep the organ preamp and cabinet power amp on separate diagrams.

1. **Split the test points.** Provide test-only taps at the generator, manual bus, scanner, organ line output, cabinet amplifier output, crossover bands and microphone pair. Establish a dry organ reference before fitting the cabinet. Preserve a mono signal up to the physical stereo capture stage where appropriate.
2. **Rebuild generator and keying.** Verify gear ratios, mains-frequency profile, foldback and drawbar wiring. Derive pickup spectra and leakage from isolated registrations. Keep one phase per wheel. Represent individual key contacts separately from wheel identity so two keys sharing a wheel still have independent contact timing. Test repeated keys, bounce, percussion stealing and retrigger while another key is held.
3. **Model the scanner.** Add *new* `hammondx_scanner.blood` for the loaded LC sections, tap weights and scanner position. Compare each tap’s group delay and amplitude before rotating between taps. Verify vibrato depth and dry mix independently for all V and C settings.
4. **Separate the amplifiers.** Add *new* `hammondx_amp.blood`. Derive tube operating points from load lines and published curves. Model coupling, bypass capacitors, expression control and feedback. Add the selected Leslie input stage, phase splitter, push-pull output and transformer load. Introduce supply sag and core saturation only where burst measurements constrain them. Keep unmeasured hysteresis explicitly provisional.
5. **Measure motion separately.** Derive crossover response with the speaker load. Capture stationary horn and drum responses at multiple angles and distances. Fit directional response, propagation delay and motor acceleration independently for each rotor. Reserve an unseen microphone position and speed transition. Model room reflections as an optional layer.
6. **Move sustained behaviour to the continuous path.** Preserve generator, scanner, percussion latch, amplifier and motor state between overlapping notes. Determine tail length from decay measurements, with a bounded silence policy for background noise. Test transport restart and an empty interval during a speed transition.

**Exit test.** Compare isolated drawbar levels, shared-wheel phase, click statistics across repeats, percussion retrigger, scanner sidebands, line-output distortion, cabinet crossover and rotor speed versus time. Report electrical and microphone errors separately. A good stereo recording cannot compensate for a wrong dry bus.

## 5. DXXX

**Current code.** [dxxx.blood](../instruments/dxxx.blood) calculates operator sine in floating point, rounds the result in one mode, uses `DxEnv.tick` and applies `quantize_ym3012` plus a low-pass inside the voice loop. Keep it as the legacy path. Target the **original DX7** first. A DX7 II needs its own evidence and profile.

**Evidence.** Consult the [DX7 service notes](https://analogpolyphonic.com/yamaha-dx7/service-notes) and Ken Shirriff’s analyses of [operator arithmetic](https://www.righto.com/2021/11/reverse-engineering-yamaha-dx7_28.html), [algorithm routing](https://www.righto.com/2021/12/yamaha-dx7-chip-reverse-engineering.html) and [output circuitry](https://www.righto.com/2022/02/yamaha-dx7-chip-reverse-engineering.html). The original output uses a BA9221 12-bit DAC with external scaling. The existing YM3012 helper name is not a hardware specification.

1. **Write a timing and arithmetic specification.** Create *new* `references/hardware/dxxx/mk1/arithmetic.md`. List master clock, slot order, operator and voice order, register widths, signedness, tables, rounding, saturation or wrap and every feedback delay. Mark each entry documented, inferred or unknown. Separate control-processor parameter mapping, envelope generation and operator execution.
2. **Build the integer reference.** In *new* `dxxx_ops.blood`, implement explicit bit extraction and width truncation with wide integer intermediates. Begin with a single carrier at fixed attenuation. Test phase wrap, quadrant boundaries, zero crossings, log-sine attenuation, exponential conversion and sign restoration. Generate tables from documented equations where possible. Record provenance and uncertainty for every reconstructed entry.
3. **Rebuild routing.** Expand `algorithm_spec` into a schedule of reads, writes, accumulator clears, sums and delayed feedback. Run all 32 algorithms using synthetic operator inputs that expose every edge. Compare intermediate integers for the first two full scheduling cycles and long feedback runs. Test feedback zero and maximum, muted operators and cancellation.
4. **Rebuild control timing.** In *new* `dxxx_eg.blood`, validate rate counters, four target levels, key scaling, velocity, pitch envelope, fixed and ratio frequency, detuning, LFO and key sync. Use timed gate changes during every stage. Keep the chip clock independent of Retake’s sample clock. Document any missing patch fields and add defaults without changing legacy constructors.
5. **Reconstruct the output board.** Emit the actual time-ordered DAC words, scale controls and hold timing. Derive the reference-voltage control, resistor network, switching, sample-and-hold and low-pass response from the board. Validate code transitions near zero and at scaling boundaries. Integrate the resulting waveform and resample to 48 kHz with a stateful rate converter. Compare against one clean mono line output before adding host panning.
6. **Optimise after equivalence.** Compare a faster per-voice implementation with the slot reference. Verify timing, feedback, polyphonic output and release over long runs. Where digital traces are unavailable, label the result an arithmetic reconstruction. A matching spectrum cannot establish agreement at every bit.

**Exit test.** Require zero mismatches on independently established digital vectors. Report vector coverage by operator, algorithm, register and boundary. Test DAC scaling and residual noise separately using quiet decays, stepped levels and dense chords. Compare carrier amplitude and sideband levels for held-out patches. Preserve the legacy `dac_mode` mapping for existing songs.

## Validation and release

### Proposed starting budgets

These are engineering targets for the first experiments. They are not measured specifications of vintage instruments. Establish repeatability and freeze the acceptance criteria before evaluating the held-out set. If the reference is noisier than a target, report the uncertainty and leave that result unresolved.

| Test | Initial criterion | Measurement |
|---|---|---|
| Numerical safety | No non-finite states, failed solves or unexpected resets | Sweep controls, minimum gates, silence, DC, bursts and 60-second high-resonance runs |
| Solver convergence | Under 0.1 dB change in linear passband response when halving the internal step | Same source, load and aligned latency. Test nonlinear harmonics separately |
| Frequency and timing | Within 3 cents on calibrated steady pitches and 5% on envelope intervals above 10 ms | Compare repeated notes and 10–90% transitions. Report short events in samples |
| Filter shape | Within 1 dB in passband and 5% in cutoff or resonant frequency | Low-level swept sine, same control voltages, no automatic normalisation |
| Nonlinear spectrum | Within 3 dB on resolved harmonics through the fifth | Include only bins at least 15 dB above local noise. Report absolute fundamental too |
| Aliasing | Unwanted folded components below −75 dB relative to the fundamental on clean fixtures | Compare with converged high-rate output. Separate intended clock or chip artefacts |
| Motion | Within 5% on modulation periods and delay excursions | Track wet channels and rotors separately through at least three cycles |
| Digital arithmetic | Exact for documented vectors | Report untested and inferred cases alongside passes |
| Retake integration | Same-build deterministic output, exact capped prefix and unchanged unrelated dry lanes | Compare full, capped, prepared, reordered and repeated renders where applicable |

Use sine sweeps and impulses only in stable operating regions. Near oscillation, measure onset, settled amplitude, frequency and decay instead of comparing individual samples. For noise, click and drift, compare distributions. Align captures once using calibrated latency. Do not time-warp the candidate into agreement.

### Merge sequence

1. **Baseline and harness.** Commit fixtures, reference manifests, measurement helpers and legacy regression tests. Record release-build time per rendered second, peak memory, prepared-key latency and worst solver iterations for a single note, a chord and a dense lane.
2. **First circuit slice.** Implement the Prophet filter bench with fixed inputs and an offline comparison. Publish the residuals, numerical stability report and CPU cost. Keep a reproducible slow reference. Extract reusable primitives only after a second block exercises them.
3. **One opt-in engine at a time.** Ship each implementation with a corresponding `instruments/<engine>_circuit_tests.blood`, source ledger, calibration profile, comparison report and known limitations. Test one control at a time before combined patches. Record results for both existing and proposed paths.
4. **Continuous playback separately.** Exercise overlapping gates, stolen voices, held pedals, edits, transport seek, loop boundaries, offline export and preview. Verify event traces and reach with [the reach tests](../checks/reach_tests.blood). Reject hidden coupling across independent lanes.
5. **Listening and rollout.** Randomise and loudness-match A/B files for listening only. Include raw captures and the legacy engine. Score timbre, attack, release, saturation, motion and note transitions separately. Keep the old implementation selectable. Change defaults only after measured improvement, performance review and explicit migration of affected songs.

### Repository checks

Run from the repository root with the workspace toolchain on `PATH`. The first five commands exercise existing packages. The release filter selects the proposed tests once their names include `circuit`.

```sh
blood check instruments
blood test instruments
blood test engine
blood test checks
blood test app
blood test instruments --release -k circuit
```

Check the selected test count. A zero-match filter supplies no evidence. Archive the toolchain version, build options, CPU, fixture hashes and results with each validation report. Keep hardware comparisons separate from deterministic CI so missing recordings appear as **unverified**, never as a pass.

### First implementation ticket

- [ ] Select one Prophet Rev 3 board and record the precise voice-card sheet, filter nodes, supply voltages and load.
- [ ] Capture the current `ProphetFilter` response for low and high drive at three cutoff and resonance positions each.
- [ ] Implement one loaded pole in Blood and an independent offline circuit. Compare DC, step, sweep and overdrive.
- [ ] Close the four-pole feedback loop, measure convergence and compare with the baseline at equal gain.
- [ ] Publish the first held-out plot and cost per voice. Decide which assumptions still require bench measurements before expanding to Rev 2.
