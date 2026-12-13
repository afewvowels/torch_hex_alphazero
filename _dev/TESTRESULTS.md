# TESTRESULTS.md
Written by the orchestrator, newest first.

## 2026-12-13 13:15 M13c-r2-claude: RESULT: M13c PASSED (585 passed, 1 skipped, 14 warnings; node 53 passed)
```
  ...
# Subtest: policyFromLogits rejects a wrong-length policy
ok 44 - policyFromLogits rejects a wrong-length policy
  ---
  duration_ms: 0.613734
  ...
# Subtest: worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
ok 45 - worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
  ---
  duration_ms: 1.720584
  ...
# Subtest: load replies loaded with n; search without a model or at the wrong size errors
ok 46 - load replies loaded with n; search without a model or at the wrong size errors
  ---
  duration_ms: 1.556523
  ...
# Subtest: search runs MCTS on the net evaluator and picks the argmax at temperature 0
ok 47 - search runs MCTS on the net evaluator and picks the argmax at temperature 0
  ---
  duration_ms: 24.520281
  ...
# Subtest: infer returns the raw session outputs for fromMoves(...).encode()
ok 48 - infer returns the raw session outputs for fromMoves(...).encode()
  ---
  duration_ms: 0.861777
  ...
# Subtest: an older load that finishes after a newer one is superseded and released
ok 49 - an older load that finishes after a newer one is superseded and released
  ---
  duration_ms: 55.206394
  ...
# Subtest: a new search stops the running one; a stopped search posts no progress after its result
ok 50 - a new search stops the running one; a stopped search posts no progress after its result
  ---
  duration_ms: 63.982859
  ...
# Subtest: cancel stops only the named search
ok 51 - cancel stops only the named search
  ---
  duration_ms: 11.30042
  ...
# Subtest: a newer load stops the search on the old session and releases it only after its run settles
ok 52 - a newer load stops the search on the old session and releases it only after its run settles
  ---
  duration_ms: 62.49915
  ...
# Subtest: unknown request types are reported
ok 53 - unknown request types are reported
  ---
  duration_ms: 0.494143
  ...
1..53
# tests 53
# suites 0
# pass 53
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 659.213624
```

## 2026-12-13 12:58 M13c-a2-claude-fix: RESULT: M13c PASSED (585 passed, 1 skipped, 14 warnings; node 53 passed)
```
  ...
# Subtest: policyFromLogits rejects a wrong-length policy
ok 44 - policyFromLogits rejects a wrong-length policy
  ---
  duration_ms: 0.469667
  ...
# Subtest: worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
ok 45 - worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
  ---
  duration_ms: 1.395857
  ...
# Subtest: load replies loaded with n; search without a model or at the wrong size errors
ok 46 - load replies loaded with n; search without a model or at the wrong size errors
  ---
  duration_ms: 1.272994
  ...
# Subtest: search runs MCTS on the net evaluator and picks the argmax at temperature 0
ok 47 - search runs MCTS on the net evaluator and picks the argmax at temperature 0
  ---
  duration_ms: 23.261542
  ...
# Subtest: infer returns the raw session outputs for fromMoves(...).encode()
ok 48 - infer returns the raw session outputs for fromMoves(...).encode()
  ---
  duration_ms: 0.804007
  ...
# Subtest: an older load that finishes after a newer one is superseded and released
ok 49 - an older load that finishes after a newer one is superseded and released
  ---
  duration_ms: 56.288474
  ...
# Subtest: a new search stops the running one; a stopped search posts no progress after its result
ok 50 - a new search stops the running one; a stopped search posts no progress after its result
  ---
  duration_ms: 63.127475
  ...
# Subtest: cancel stops only the named search
ok 51 - cancel stops only the named search
  ---
  duration_ms: 10.857868
  ...
# Subtest: a newer load stops the search on the old session and releases it only after its run settles
ok 52 - a newer load stops the search on the old session and releases it only after its run settles
  ---
  duration_ms: 62.953174
  ...
# Subtest: unknown request types are reported
ok 53 - unknown request types are reported
  ---
  duration_ms: 0.428186
  ...
1..53
# tests 53
# suites 0
# pass 53
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 661.1295
```

## 2026-12-13 12:43 M13c-r1-claude: RESULT: M13c PASSED (575 passed, 1 skipped, 14 warnings; node 53 passed)
```
  ...
# Subtest: policyFromLogits rejects a wrong-length policy
ok 44 - policyFromLogits rejects a wrong-length policy
  ---
  duration_ms: 0.351226
  ...
# Subtest: worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
ok 45 - worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
  ---
  duration_ms: 1.090775
  ...
# Subtest: load replies loaded with n; search without a model or at the wrong size errors
ok 46 - load replies loaded with n; search without a model or at the wrong size errors
  ---
  duration_ms: 0.989881
  ...
# Subtest: search runs MCTS on the net evaluator and picks the argmax at temperature 0
ok 47 - search runs MCTS on the net evaluator and picks the argmax at temperature 0
  ---
  duration_ms: 17.167279
  ...
# Subtest: infer returns the raw session outputs for fromMoves(...).encode()
ok 48 - infer returns the raw session outputs for fromMoves(...).encode()
  ---
  duration_ms: 0.789427
  ...
# Subtest: an older load that finishes after a newer one is superseded and released
ok 49 - an older load that finishes after a newer one is superseded and released
  ---
  duration_ms: 58.981857
  ...
# Subtest: a new search stops the running one; a stopped search posts no progress after its result
ok 50 - a new search stops the running one; a stopped search posts no progress after its result
  ---
  duration_ms: 67.226941
  ...
# Subtest: cancel stops only the named search
ok 51 - cancel stops only the named search
  ---
  duration_ms: 14.468933
  ...
# Subtest: a newer load stops the search on the old session and releases it only after its run settles
ok 52 - a newer load stops the search on the old session and releases it only after its run settles
  ---
  duration_ms: 69.317263
  ...
# Subtest: unknown request types are reported
ok 53 - unknown request types are reported
  ---
  duration_ms: 0.961869
  ...
1..53
# tests 53
# suites 0
# pass 53
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 555.853512
```

## 2026-12-13 12:28 M13c-a1-claude: RESULT: M13c PASSED (575 passed, 1 skipped, 14 warnings; node 53 passed)
```
  ...
# Subtest: policyFromLogits rejects a wrong-length policy
ok 44 - policyFromLogits rejects a wrong-length policy
  ---
  duration_ms: 0.543486
  ...
# Subtest: worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
ok 45 - worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
  ---
  duration_ms: 1.57212
  ...
# Subtest: load replies loaded with n; search without a model or at the wrong size errors
ok 46 - load replies loaded with n; search without a model or at the wrong size errors
  ---
  duration_ms: 1.418895
  ...
# Subtest: search runs MCTS on the net evaluator and picks the argmax at temperature 0
ok 47 - search runs MCTS on the net evaluator and picks the argmax at temperature 0
  ---
  duration_ms: 16.934107
  ...
# Subtest: infer returns the raw session outputs for fromMoves(...).encode()
ok 48 - infer returns the raw session outputs for fromMoves(...).encode()
  ---
  duration_ms: 0.676375
  ...
# Subtest: an older load that finishes after a newer one is superseded and released
ok 49 - an older load that finishes after a newer one is superseded and released
  ---
  duration_ms: 57.312638
  ...
# Subtest: a new search stops the running one; a stopped search posts no progress after its result
ok 50 - a new search stops the running one; a stopped search posts no progress after its result
  ---
  duration_ms: 67.495144
  ...
# Subtest: cancel stops only the named search
ok 51 - cancel stops only the named search
  ---
  duration_ms: 10.91964
  ...
# Subtest: a newer load stops the search on the old session and releases it only after its run settles
ok 52 - a newer load stops the search on the old session and releases it only after its run settles
  ---
  duration_ms: 61.249944
  ...
# Subtest: unknown request types are reported
ok 53 - unknown request types are reported
  ---
  duration_ms: 1.135291
  ...
1..53
# tests 53
# suites 0
# pass 53
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 562.257929
```

## 2026-12-12 16:08 M12-r1-claude: RESULT: M12 PASSED (467 passed, 1 skipped, 14 warnings; node 53 passed)
```
  ...
# Subtest: policyFromLogits rejects a wrong-length policy
ok 44 - policyFromLogits rejects a wrong-length policy
  ---
  duration_ms: 0.468377
  ...
# Subtest: worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
ok 45 - worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
  ---
  duration_ms: 1.186885
  ...
# Subtest: load replies loaded with n; search without a model or at the wrong size errors
ok 46 - load replies loaded with n; search without a model or at the wrong size errors
  ---
  duration_ms: 1.009837
  ...
# Subtest: search runs MCTS on the net evaluator and picks the argmax at temperature 0
ok 47 - search runs MCTS on the net evaluator and picks the argmax at temperature 0
  ---
  duration_ms: 16.874459
  ...
# Subtest: infer returns the raw session outputs for fromMoves(...).encode()
ok 48 - infer returns the raw session outputs for fromMoves(...).encode()
  ---
  duration_ms: 0.54792
  ...
# Subtest: an older load that finishes after a newer one is superseded and released
ok 49 - an older load that finishes after a newer one is superseded and released
  ---
  duration_ms: 60.123516
  ...
# Subtest: a new search stops the running one; a stopped search posts no progress after its result
ok 50 - a new search stops the running one; a stopped search posts no progress after its result
  ---
  duration_ms: 68.39478
  ...
# Subtest: cancel stops only the named search
ok 51 - cancel stops only the named search
  ---
  duration_ms: 14.79244
  ...
# Subtest: a newer load stops the search on the old session and releases it only after its run settles
ok 52 - a newer load stops the search on the old session and releases it only after its run settles
  ---
  duration_ms: 67.759996
  ...
# Subtest: unknown request types are reported
ok 53 - unknown request types are reported
  ---
  duration_ms: 1.063063
  ...
1..53
# tests 53
# suites 0
# pass 53
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 531.57038
```

## 2026-12-12 15:35 M12-a1-claude: RESULT: M12 PASSED (467 passed, 1 skipped, 14 warnings; node 53 passed)
```
  ...
# Subtest: policyFromLogits rejects a wrong-length policy
ok 44 - policyFromLogits rejects a wrong-length policy
  ---
  duration_ms: 0.361352
  ...
# Subtest: worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
ok 45 - worker.js imports the ORT version written in web/vendor/ort/VERSION, literally
  ---
  duration_ms: 1.116211
  ...
# Subtest: load replies loaded with n; search without a model or at the wrong size errors
ok 46 - load replies loaded with n; search without a model or at the wrong size errors
  ---
  duration_ms: 1.003375
  ...
# Subtest: search runs MCTS on the net evaluator and picks the argmax at temperature 0
ok 47 - search runs MCTS on the net evaluator and picks the argmax at temperature 0
  ---
  duration_ms: 15.877279
  ...
# Subtest: infer returns the raw session outputs for fromMoves(...).encode()
ok 48 - infer returns the raw session outputs for fromMoves(...).encode()
  ---
  duration_ms: 0.531299
  ...
# Subtest: an older load that finishes after a newer one is superseded and released
ok 49 - an older load that finishes after a newer one is superseded and released
  ---
  duration_ms: 60.010433
  ...
# Subtest: a new search stops the running one; a stopped search posts no progress after its result
ok 50 - a new search stops the running one; a stopped search posts no progress after its result
  ---
  duration_ms: 67.258029
  ...
# Subtest: cancel stops only the named search
ok 51 - cancel stops only the named search
  ---
  duration_ms: 16.376117
  ...
# Subtest: a newer load stops the search on the old session and releases it only after its run settles
ok 52 - a newer load stops the search on the old session and releases it only after its run settles
  ---
  duration_ms: 66.993869
  ...
# Subtest: unknown request types are reported
ok 53 - unknown request types are reported
  ---
  duration_ms: 1.046588
  ...
1..53
# tests 53
# suites 0
# pass 53
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 540.849081
```

## 2026-12-12 15:20 M11-r1-claude: RESULT: M11 PASSED (452 passed, 1 skipped, 12 warnings; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.977763
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.468403
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.667647
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.7316
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.191616
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.62204
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.442425
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.669906
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.856164
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.558523
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 236.899552
```

## 2026-12-12 14:47 M11-a2-claude: RESULT: M11 PASSED (452 passed, 1 skipped, 12 warnings; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 1.129738
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.807853
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.694952
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.73144
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.66626
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 12.893603
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.442556
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 8.907099
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.883652
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 11.124283
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 259.083722
```

## 2026-12-12 14:37 M11-a1-claude: RESULT: M11 FAILED (1 failed, 443 passed, 4 skipped, 2 warnings, 5 errors)
```
single_torch_thread = None
    @pytest.fixture(scope="module")
    def exports(tmp_path_factory, single_torch_thread):
        from hexaz.export import export_onnx
        directory = tmp_path_factory.mktemp("m11_models")
        configs = {4: load_config(TINY), 7: validate_config({"run": "default"})}
        exported = {}
        for n, cfg in configs.items():
            net = make_net(cfg)
            path = directory / f"hex{n}.onnx"
>           export_onnx(net, n, path)
tests/milestones/test_M11.py:46: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
hexaz/export.py:109: in export_onnx
    torch.onnx.export(net, (dummy,), str(tmp), **kwargs)
../../docs/venv/lib/python3.14/site-packages/torch/onnx/__init__.py:337: in export
    export(
../../docs/venv/lib/python3.14/site-packages/torch/onnx/_internal/torchscript_exporter/utils.py:550: in export
    _export(
../../docs/venv/lib/python3.14/site-packages/torch/onnx/_internal/torchscript_exporter/utils.py:1586: in _export
    proto = onnx_proto_utils._add_onnxscript_fn(
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
model_bytes = b'\x08\x08\x12\x07pytorch\x1a\x062.15.0:\xc6\x8f\n\n\xb8\x01\n\x05board\n\ronnx::Conv_81\n\ronnx::Conv_82\x12\x1a/stem...x08\n\x02\x08\x01\n\x02\x08\x11b\x17\n\x05value\x12\x0e\n\x0c\x08\x01\x12\x08\n\x02\x08\x01\n\x02\x08\x01B\x02\x10\x11'
custom_opsets = {}
    def _add_onnxscript_fn(
        model_bytes: bytes,
        custom_opsets: Mapping[str, int],
    ) -> bytes:
        """Insert model-included custom onnx-script function into ModelProto"""
        try:
            import onnx
        except ImportError as e:
>           raise errors.OnnxExporterError("Module onnx is not installed!") from e
E           torch.onnx.OnnxExporterError: Module onnx is not installed!
../../docs/venv/lib/python3.14/site-packages/torch/onnx/_internal/torchscript_exporter/onnx_proto_utils.py:185: OnnxExporterError
=================================== FAILURES ===================================
_________ test_dev_fixture_is_repeatable_and_contains_raw_cpu_outputs __________
tmp_path = PosixPath('/tmp/pytest-of-keith/pytest-176/test_dev_fixture_is_repeatable0')
single_torch_thread = None
    def test_dev_fixture_is_repeatable_and_contains_raw_cpu_outputs(tmp_path, single_torch_thread):
        from hexaz.export import export_dev
>       import onnxruntime as ort
E       ModuleNotFoundError: No module named 'onnxruntime'
tests/milestones/test_M11.py:53: ModuleNotFoundError
=============================== warnings summary ===============================
tests/milestones/test_M11.py::test_onnx_has_fixed_tensor_names_shapes_and_opset[4]
  /home/keith/ai-projects/projects/torch_hex_alphazero/hexaz/export.py:109: DeprecationWarning: You are using the legacy TorchScript-based ONNX export. Starting in PyTorch 2.9, the new torch.export-based ONNX exporter has become the default. Learn more about the new export logic: https://docs.pytorch.org/docs/stable/onnx_export.html. For exporting control flow: https://pytorch.org/tutorials/beginner/onnx/export_control_flow_model_to_onnx_tutorial.html
    torch.onnx.export(net, (dummy,), str(tmp), **kwargs)
tests/milestones/test_M11.py::test_onnx_has_fixed_tensor_names_shapes_and_opset[4]
  /home/keith/ai-projects/docs/venv/lib/python3.14/site-packages/torch/onnx/_internal/torchscript_exporter/utils.py:218: DeprecationWarning: The feature will be removed. Please remove usage of this function
    setup_onnx_logging(verbose) as log_ctx,
-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED tests/milestones/test_M11.py::test_dev_fixture_is_repeatable_and_contains_raw_cpu_outputs
ERROR tests/milestones/test_M11.py::test_onnx_has_fixed_tensor_names_shapes_and_opset[4]
ERROR tests/milestones/test_M11.py::test_onnx_has_fixed_tensor_names_shapes_and_opset[7]
ERROR tests/milestones/test_M11.py::test_parity_reports_max_error_for_both_heads[4-0-0.25]
ERROR tests/milestones/test_M11.py::test_parity_reports_max_error_for_both_heads[7--0.5-0]
ERROR tests/milestones/test_M11.py::test_default_7x7_model_is_under_two_megabytes
1 failed, 443 passed, 4 skipped, 2 warnings, 5 errors in 209.96s (0:03:29)
```

## 2026-12-11 21:35 M10b-r1-claude: RESULT: M10b PASSED (405 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.853331
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.453583
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.320065
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.477043
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.111159
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.335118
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.510568
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 8.355737
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 1.020117
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 7.077563
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 229.955103
```

## 2026-12-11 21:23 M10b-a1-claude: RESULT: M10b PASSED (405 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.977659
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 2.050722
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.741099
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.978859
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.281736
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.484861
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.482394
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.561344
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.877612
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.585666
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 238.349654
```

## 2026-12-11 16:11 M10a-r1-claude: RESULT: M10a PASSED (364 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 1.000101
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.352752
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.887506
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.633799
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.529528
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.477271
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.516602
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.860526
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.875629
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.515368
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 236.657901
```

## 2026-12-11 16:04 M10a-a2-junior: RESULT: M10a PASSED (364 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.757865
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.34755
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.460181
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.4508
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.197525
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 9.178675
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.368262
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.891828
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.837653
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.157269
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 242.862516
```

## 2026-12-11 15:26 M10a-a1-junior: RESULT: M10a FAILED ((orchestrator: the test command timed out))
```
(orchestrator: the test command timed out)
```

## 2026-12-11 13:30 M9-r1-claude: RESULT: M9 PASSED (336 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 1.00913
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.820156
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.758672
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.740258
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 0.305449
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 12.900286
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.575613
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.731126
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.992603
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 7.598007
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 279.990387
```

## 2026-12-11 13:23 M9-a1-codex: RESULT: M9 PASSED (336 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.992848
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.963266
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.672065
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.86111
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 0.28865
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.620297
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.443906
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.731169
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.875627
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.07993
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 240.316138
```

## 2026-12-11 13:08 M8-r2-claude: RESULT: M8 PASSED (316 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.770788
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.289159
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.581968
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.706642
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.151315
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.619214
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.439815
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.655305
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.849809
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.325258
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 243.38613
```

## 2026-12-11 13:04 M8-a2-junior-fix: RESULT: M8 PASSED (316 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.968171
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.381707
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.730584
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.710088
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.158636
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.445706
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.444797
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.628448
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.88252
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.385891
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 252.975518
```

## 2026-12-11 12:16 M8-r1-claude: RESULT: M8 PASSED (309 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.9952
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.350497
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.642274
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.73015
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.199904
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.489742
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.436135
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.662308
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.88546
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.220967
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 246.20537
```

## 2026-12-11 12:11 M8-a1-junior: RESULT: M8 PASSED (309 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 1.027873
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.389256
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.612031
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.675283
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.216586
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.217528
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.460817
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.574796
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.848749
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.255432
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 242.465714
```

## 2026-12-11 11:07 M7-r1-claude: RESULT: M7 PASSED (272 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.81821
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.384876
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.357056
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.615573
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.12891
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 9.398193
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.537694
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.897339
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.863419
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.85039
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 228.776924
```

## 2026-12-11 11:02 M7-a1-junior: RESULT: M7 PASSED (272 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.911712
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.281565
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.441853
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 2.360295
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 0.280348
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.31162
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.504325
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 6.297594
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.861897
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.65095
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 236.699077
```

## 2026-12-11 09:49 M6-r1-claude: RESULT: M6 PASSED (248 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.953436
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.416533
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.560102
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.699749
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.315476
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.675273
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.500713
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.75693
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.852708
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.46007
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 242.38353
```

## 2026-12-11 09:45 M6-a1-junior: RESULT: M6 PASSED (248 passed, 1 skipped; node 36 passed)
```
  ...
# Subtest: stubEvaluate: 3x3 swap-available and post-swap, hand-computed
ok 27 - stubEvaluate: 3x3 swap-available and post-swap, hand-computed
  ---
  duration_ms: 0.960135
  ...
# Subtest: mulberry32: deterministic per seed, draws in [0, 1)
ok 28 - mulberry32: deterministic per seed, draws in [0, 1)
  ---
  duration_ms: 1.62916
  ...
# Subtest: search: empty 2x2 at 1 and 2 sims, hand-traced
ok 29 - search: empty 2x2 at 1 and 2 sims, hand-traced
  ---
  duration_ms: 1.610592
  ...
# Subtest: search: terminal root throws, zero sims is empty, state is not mutated
ok 30 - search: terminal root throws, zero sims is empty, state is not mutated
  ---
  duration_ms: 1.738553
  ...
# Subtest: search: shouldStop before the first sim stops with zero visits
ok 31 - search: shouldStop before the first sim stops with zero visits
  ---
  duration_ms: 1.284323
  ...
# Subtest: search: onProgress fires at the default interval of 16
ok 32 - search: onProgress fires at the default interval of 16
  ---
  duration_ms: 8.391043
  ...
# Subtest: selectAction: ties go to the lowest index; bad inputs throw
ok 33 - selectAction: ties go to the lowest index; bad inputs throw
  ---
  duration_ms: 0.453213
  ...
# Subtest: selectAction: sampling never lands on a zero-visit action
ok 34 - selectAction: sampling never lands on a zero-visit action
  ---
  duration_ms: 5.616302
  ...
# Subtest: search: with the swap rule the SWAP edge is descended and backed up
ok 35 - search: with the swap rule the SWAP edge is descended and backed up
  ---
  duration_ms: 0.863288
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 36 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 6.914937
  ...
1..36
# tests 36
# suites 0
# pass 36
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 230.961368
```

## 2026-12-11 00:53 M5-r1-claude: RESULT: M5 PASSED (238 passed, 1 skipped; node 18 passed)
```
  ...
# Subtest: hand-worked White-to-move state: planes, mask and canonical maps
ok 9 - hand-worked White-to-move state: planes, mask and canonical maps
  ---
  duration_ms: 0.648356
  ...
# Subtest: diagonal swap keeps the cell; off-diagonal swap moves the stone
ok 10 - diagonal swap keeps the cell; off-diagonal swap moves the stone
  ---
  duration_ms: 0.616072
  ...
# Subtest: rule planes follow the rule and the swap availability
ok 11 - rule planes follow the rule and the swap availability
  ---
  duration_ms: 0.442756
  ...
# Subtest: rot180Action is an involution over every action, SWAP fixed
ok 12 - rot180Action is an involution over every action, SWAP fixed
  ---
  duration_ms: 0.609941
  ...
# Subtest: the constructor accepts 2 and 13 and rejects everything else
ok 13 - the constructor accepts 2 and 13 and rejects everything else
  ---
  duration_ms: 0.734013
  ...
# Subtest: play and rot180Action reject non-integer and out-of-range actions
ok 14 - play and rot180Action reject non-integer and out-of-range actions
  ---
  duration_ms: 0.591362
  ...
# Subtest: decodePolicy rejects vectors of the wrong length
ok 15 - decodePolicy rejects vectors of the wrong length
  ---
  duration_ms: 0.667653
  ...
# Subtest: mutating a played state cannot reach the original
ok 16 - mutating a played state cannot reach the original
  ---
  duration_ms: 0.520658
  ...
# Subtest: NEIGHBOR_OFFSETS is the fixed SPEC 2.3 order
ok 17 - NEIGHBOR_OFFSETS is the fixed SPEC 2.3 order
  ---
  duration_ms: 1.390588
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 18 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 7.299166
  ...
1..18
# tests 18
# suites 0
# pass 18
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 140.841729
```

## 2026-12-11 00:47 M5-a2-claude: RESULT: M5 PASSED (238 passed, 1 skipped; node 18 passed)
```
  ...
# Subtest: hand-worked White-to-move state: planes, mask and canonical maps
ok 9 - hand-worked White-to-move state: planes, mask and canonical maps
  ---
  duration_ms: 0.630232
  ...
# Subtest: diagonal swap keeps the cell; off-diagonal swap moves the stone
ok 10 - diagonal swap keeps the cell; off-diagonal swap moves the stone
  ---
  duration_ms: 0.590094
  ...
# Subtest: rule planes follow the rule and the swap availability
ok 11 - rule planes follow the rule and the swap availability
  ---
  duration_ms: 0.460707
  ...
# Subtest: rot180Action is an involution over every action, SWAP fixed
ok 12 - rot180Action is an involution over every action, SWAP fixed
  ---
  duration_ms: 0.600531
  ...
# Subtest: the constructor accepts 2 and 13 and rejects everything else
ok 13 - the constructor accepts 2 and 13 and rejects everything else
  ---
  duration_ms: 0.793382
  ...
# Subtest: play and rot180Action reject non-integer and out-of-range actions
ok 14 - play and rot180Action reject non-integer and out-of-range actions
  ---
  duration_ms: 0.62958
  ...
# Subtest: decodePolicy rejects vectors of the wrong length
ok 15 - decodePolicy rejects vectors of the wrong length
  ---
  duration_ms: 0.683433
  ...
# Subtest: mutating a played state cannot reach the original
ok 16 - mutating a played state cannot reach the original
  ---
  duration_ms: 1.928492
  ...
# Subtest: NEIGHBOR_OFFSETS is the fixed SPEC 2.3 order
ok 17 - NEIGHBOR_OFFSETS is the fixed SPEC 2.3 order
  ---
  duration_ms: 0.35647
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 18 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 7.894681
  ...
1..18
# tests 18
# suites 0
# pass 18
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 128.54113
```

## 2026-12-11 00:44 M5-a1-claude: RESULT: M5 FAILED (1 failed, 236 passed, 2 skipped)
```
..................................................F..................... [ 30%]
........................................................................ [ 60%]
.....................................s.................................. [ 90%]
................s......                                                  [100%]
=================================== FAILURES ===================================
________________ test_search_fixture_regenerates_byte_identical ________________
tmp_path = PosixPath('/tmp/pytest-of-keith/pytest-0/test_search_fixture_regenerate0')
    def test_search_fixture_regenerates_byte_identical(tmp_path):
        committed = SEARCH_JSON.read_bytes()
        tree = tmp_path / "tree"
        (tree / "scripts").mkdir(parents=True)
        for src in SCRIPTS.glob("*.py"):
            shutil.copy2(src, tree / "scripts" / src.name)
        foreign = tmp_path / "elsewhere"
        foreign.mkdir()
        out = tree / "tests" / "fixtures" / "search.json"
        assert not out.exists()
        # hexaz comes from the documented editable install, nothing else.
        proc = subprocess.run(
            [sys.executable, str(tree / "scripts" / "make_fixtures.py")],
            cwd=str(foreign),
            capture_output=True,
            text=True,
            timeout=300,
        )
>       assert proc.returncode == 0, proc.stderr
E       AssertionError: Traceback (most recent call last):
E           File "/tmp/pytest-of-keith/pytest-0/test_search_fixture_regenerate0/tree/scripts/make_fixtures.py", line 25, in <module>
E             from hexaz import runio
E         ModuleNotFoundError: No module named 'hexaz'
E         
E       assert 1 == 0
E        +  where 1 = CompletedProcess(args=['/home/keith/ai-projects/docs/venv/bin/python', '/tmp/pytest-of-keith/pytest-0/test_search_fixt...ake_fixtures.py", line 25, in <module>\n    from hexaz import runio\nModuleNotFoundError: No module named \'hexaz\'\n').returncode
tests/milestones/test_M5.py:478: AssertionError
=========================== short test summary info ============================
FAILED tests/milestones/test_M5.py::test_search_fixture_regenerates_byte_identical
1 failed, 236 passed, 2 skipped in 62.19s (0:01:02)
```

## 2026-12-10 22:22 M4b-r1-claude: RESULT: M4b PASSED (213 passed, 2 skipped; node 18 passed)
```
  ...
# Subtest: hand-worked White-to-move state: planes, mask and canonical maps
ok 9 - hand-worked White-to-move state: planes, mask and canonical maps
  ---
  duration_ms: 0.703943
  ...
# Subtest: diagonal swap keeps the cell; off-diagonal swap moves the stone
ok 10 - diagonal swap keeps the cell; off-diagonal swap moves the stone
  ---
  duration_ms: 0.651417
  ...
# Subtest: rule planes follow the rule and the swap availability
ok 11 - rule planes follow the rule and the swap availability
  ---
  duration_ms: 0.489993
  ...
# Subtest: rot180Action is an involution over every action, SWAP fixed
ok 12 - rot180Action is an involution over every action, SWAP fixed
  ---
  duration_ms: 0.68978
  ...
# Subtest: the constructor accepts 2 and 13 and rejects everything else
ok 13 - the constructor accepts 2 and 13 and rejects everything else
  ---
  duration_ms: 1.351266
  ...
# Subtest: play and rot180Action reject non-integer and out-of-range actions
ok 14 - play and rot180Action reject non-integer and out-of-range actions
  ---
  duration_ms: 0.647487
  ...
# Subtest: decodePolicy rejects vectors of the wrong length
ok 15 - decodePolicy rejects vectors of the wrong length
  ---
  duration_ms: 0.670447
  ...
# Subtest: mutating a played state cannot reach the original
ok 16 - mutating a played state cannot reach the original
  ---
  duration_ms: 1.908871
  ...
# Subtest: NEIGHBOR_OFFSETS is the fixed SPEC 2.3 order
ok 17 - NEIGHBOR_OFFSETS is the fixed SPEC 2.3 order
  ---
  duration_ms: 0.345812
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 18 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 7.730869
  ...
1..18
# tests 18
# suites 0
# pass 18
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 138.944759
```

## 2026-12-10 22:19 M4b-a1-junior: RESULT: M4b PASSED (213 passed, 2 skipped; node 18 passed)
```
  ...
# Subtest: hand-worked White-to-move state: planes, mask and canonical maps
ok 9 - hand-worked White-to-move state: planes, mask and canonical maps
  ---
  duration_ms: 0.664887
  ...
# Subtest: diagonal swap keeps the cell; off-diagonal swap moves the stone
ok 10 - diagonal swap keeps the cell; off-diagonal swap moves the stone
  ---
  duration_ms: 0.635763
  ...
# Subtest: rule planes follow the rule and the swap availability
ok 11 - rule planes follow the rule and the swap availability
  ---
  duration_ms: 0.46526
  ...
# Subtest: rot180Action is an involution over every action, SWAP fixed
ok 12 - rot180Action is an involution over every action, SWAP fixed
  ---
  duration_ms: 0.859601
  ...
# Subtest: the constructor accepts 2 and 13 and rejects everything else
ok 13 - the constructor accepts 2 and 13 and rejects everything else
  ---
  duration_ms: 0.704124
  ...
# Subtest: play and rot180Action reject non-integer and out-of-range actions
ok 14 - play and rot180Action reject non-integer and out-of-range actions
  ---
  duration_ms: 0.579225
  ...
# Subtest: decodePolicy rejects vectors of the wrong length
ok 15 - decodePolicy rejects vectors of the wrong length
  ---
  duration_ms: 0.668128
  ...
# Subtest: mutating a played state cannot reach the original
ok 16 - mutating a played state cannot reach the original
  ---
  duration_ms: 1.542742
  ...
# Subtest: NEIGHBOR_OFFSETS is the fixed SPEC 2.3 order
ok 17 - NEIGHBOR_OFFSETS is the fixed SPEC 2.3 order
  ---
  duration_ms: 0.359354
  ...
# Subtest: web/package.json is a private ES module package with no dependencies
ok 18 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 7.708906
  ...
1..18
# tests 18
# suites 0
# pass 18
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 146.049043
```

## 2026-12-10 21:59 M4a-r4-claude: RESULT: M4a PASSED (213 passed, 2 skipped; node 1 passed)
```
........................................................................ [ 33%]
........................................................................ [ 66%]
.............s..................................................s......  [100%]
213 passed, 2 skipped in 59.55s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.297672
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 80.285774
```

## 2026-12-10 21:56 M4a-a3-junior-fix: RESULT: M4a PASSED (213 passed, 2 skipped; node 1 passed)
```
........................................................................ [ 33%]
........................................................................ [ 66%]
.............s..................................................s......  [100%]
213 passed, 2 skipped in 59.23s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.372222
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 80.513513
```

## 2026-12-10 21:18 M4a-r3-claude: RESULT: M4a PASSED (209 passed, 2 skipped; node 1 passed)
```
........................................................................ [ 34%]
........................................................................ [ 68%]
.........s..................................................s......      [100%]
209 passed, 2 skipped in 60.39s (0:01:00)
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.297671
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 89.990304
```

## 2026-12-10 20:48 M4a-a1-junior: RESULT: M4a PASSED (209 passed, 2 skipped; node 1 passed)
```
........................................................................ [ 34%]
........................................................................ [ 68%]
.........s..................................................s......      [100%]
209 passed, 2 skipped in 59.04s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.236219
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 79.991619
```

## 2026-12-10 20:31 M3-r2-claude: RESULT: M3 PASSED (203 passed, 2 skipped; node 1 passed)
```
........................................................................ [ 35%]
........................................................................ [ 70%]
...s..................................................s......            [100%]
203 passed, 2 skipped in 59.81s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.33673
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 90.209795
```

## 2026-12-10 19:48 M3-a1-junior: RESULT: M3 PASSED (203 passed, 2 skipped; node 1 passed)
```
........................................................................ [ 35%]
........................................................................ [ 70%]
...s..................................................s......            [100%]
203 passed, 2 skipped in 59.23s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.37052
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 80.954727
```

## 2026-12-10 19:37 M2-r1-claude: RESULT: M2 PASSED (190 passed, 2 skipped; node 1 passed)
```
........................................................................ [ 37%]
....................................................................s... [ 75%]
...............................................s                         [100%]
190 passed, 2 skipped in 7.33s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.406479
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 88.654043
```

## 2026-12-10 19:32 M2-a2-claude: RESULT: M2 PASSED (190 passed, 2 skipped; node 1 passed)
```
........................................................................ [ 37%]
....................................................................s... [ 75%]
...............................................s                         [100%]
190 passed, 2 skipped in 7.04s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.268507
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 80.273848
```

## 2026-12-10 19:30 M2-a1-claude: RESULT: M2 FAILED (1 failed, 189 passed, 2 skipped)
```
...............F........................................................ [ 37%]
....................................................................s... [ 75%]
...............................................s                         [100%]
=================================== FAILURES ===================================
__________ test_terminal_winner_connects_top_bottom_in_canonical_view __________
    def test_terminal_winner_connects_top_bottom_in_canonical_view():
        rng = random.Random(2026)
        covered = set()
        swaps = 0
        games = 0
        while games < 50:
            n = 3 + games % 5  # sizes 3..7
            swap_rule = (games // 5) % 2 == 1
            force_swap = swap_rule and games % 3 == 0
            s, _ = _random_game(rng, n, swap_rule, force_swap=force_swap)
            assert s.is_terminal()
            if swap_action(n) in s.moves:
                swaps += 1
            # The side to move is the loser; the winner's stones are plane 1.
            assert s.to_move == -s.winner
            planes = s.encode()
>           assert _top_bottom(planes[1]), f"n={n} moves={s.moves}"
E           AssertionError: n=4 moves=[14, 3, 0, 11, 2, 4, 8, 5, 15, 1, 13, 10, 9, 6]
E           assert False
E            +  where False = _top_bottom(array([[0., 1., 0., 1.],\n       [1., 1., 1., 0.],\n       [0., 0., 1., 1.],\n       [0., 0., 0., 0.]], dtype=float32))
tests/milestones/test_M2.py:120: AssertionError
=========================== short test summary info ============================
FAILED tests/milestones/test_M2.py::test_terminal_winner_connects_top_bottom_in_canonical_view
1 failed, 189 passed, 2 skipped in 7.29s
```

## 2026-12-10 19:25 M1-r2-claude: RESULT: M1 PASSED (161 passed, 2 skipped; node 1 passed)
```
........................................................................ [ 44%]
.......................................s................................ [ 88%]
..................s                                                      [100%]
161 passed, 2 skipped in 6.92s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.354116
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 90.329325
```

## 2026-12-10 18:06 M1-a1-junior: RESULT: M1 PASSED (161 passed, 2 skipped; node 1 passed)
```
........................................................................ [ 44%]
.......................................s................................ [ 88%]
..................s                                                      [100%]
161 passed, 2 skipped in 7.37s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.852796
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 85.676597
```

## 2026-12-10 17:00 M0-r1-claude: RESULT: M0 PASSED (100 passed, 2 skipped; node 1 passed)
```
........................................................s............... [ 70%]
.............................s                                           [100%]
100 passed, 2 skipped in 6.08s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.252343
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 78.992869
```

## 2026-12-10 16:58 M0-a1-claude: RESULT: M0 PASSED (100 passed, 2 skipped; node 1 passed)
```
........................................................s............... [ 70%]
.............................s                                           [100%]
100 passed, 2 skipped in 6.04s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.451257
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 78.916634
```

## 2026-12-10 16:49 M0-r5-claude: RESULT: M0 PASSED (# duration_ms 77.546893)
```
........................................................s............... [ 72%]
...........................s                                             [100%]
98 passed, 2 skipped in 5.65s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.389817
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 77.546893
```

## 2026-12-10 16:46 M0-e1f1-codex: RESULT: M0 PASSED (# duration_ms 79.024559)
```
........................................................s............... [ 72%]
...........................s                                             [100%]
98 passed, 2 skipped in 5.88s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.319611
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 79.024559
```

## 2026-12-10 16:45 M0-r4-claude: RESULT: M0 PASSED (# duration_ms 77.248909)
```
........................................................s............... [ 73%]
.........................s                                               [100%]
96 passed, 2 skipped in 5.19s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.257473
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 77.248909
```

## 2026-12-10 16:43 M0-e1-codex: RESULT: M0 PASSED (# duration_ms 79.269357)
```
........................................................s............... [ 73%]
.........................s                                               [100%]
96 passed, 2 skipped in 5.04s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.240032
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 79.269357
```

## 2026-12-10 16:42 M0-r3-claude: RESULT: M0 PASSED (# duration_ms 77.787236)
```
........................................................s............... [ 74%]
........................s                                                [100%]
95 passed, 2 skipped in 4.79s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.308171
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 77.787236
```

## 2026-12-10 16:40 M0-a3-claude-fix: RESULT: M0 PASSED (# duration_ms 77.219724)
```
........................................................s............... [ 74%]
........................s                                                [100%]
95 passed, 2 skipped in 4.80s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.277006
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 77.219724
```

## 2026-12-10 16:39 M0-r2-claude: RESULT: M0 PASSED (# duration_ms 76.848578)
```
........................................................s............... [ 75%]
......................s                                                  [100%]
93 passed, 2 skipped in 4.91s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.330062
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 76.848578
```

## 2026-12-10 16:37 M0-a2-claude-fix: RESULT: M0 PASSED (# duration_ms 78.372222)
```
........................................................s............... [ 75%]
......................s                                                  [100%]
93 passed, 2 skipped in 4.92s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.289373
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 78.372222
```

## 2026-12-10 16:35 M0-r1-claude: RESULT: M0 PASSED (# duration_ms 77.504668)
```
........................................................s............... [ 77%]
....................s                                                    [100%]
91 passed, 2 skipped in 4.29s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.274718
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 77.504668
```

## 2026-12-10 16:33 M0-a1-claude: RESULT: M0 PASSED (# duration_ms 77.336223)
```
........................................................s............... [ 77%]
....................s                                                    [100%]
91 passed, 2 skipped in 4.34s
TAP version 13
# Subtest: web/package.json is a private ES module package with no dependencies
ok 1 - web/package.json is a private ES module package with no dependencies
  ---
  duration_ms: 5.222429
  ...
1..1
# tests 1
# suites 0
# pass 1
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 77.336223
```

## 2026-12-10 16:20 M0-e1f1-codex: RESULT: M0 FAILED (/usr/bin/python3: No module named pytest)
```
/usr/bin/python3: No module named pytest
```

## 2026-12-10 16:19 M0-e1-codex: RESULT: M0 FAILED (/usr/bin/python3: No module named pytest)
```
/usr/bin/python3: No module named pytest
```

## 2026-12-10 16:18 M0-a3-claude: RESULT: M0 FAILED (/usr/bin/python3: No module named pytest)
```
/usr/bin/python3: No module named pytest
```

## 2026-12-10 16:17 M0-a2-claude: RESULT: M0 FAILED (/usr/bin/python3: No module named pytest)
```
/usr/bin/python3: No module named pytest
```

## 2026-12-10 16:16 M0-a1-claude: RESULT: M0 FAILED (/usr/bin/python3: No module named pytest)
```
/usr/bin/python3: No module named pytest
```
