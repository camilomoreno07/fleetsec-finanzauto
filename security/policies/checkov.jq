length == 1 and (.[0] |
  .check_type == "terraform" and
  .summary.failed == 0 and .summary.skipped == 0 and .summary.parsing_errors == 0 and
  .results.failed_checks == [] and .results.skipped_checks == [] and
  .results.parsing_errors == [] and
  (.results.passed_checks | type == "array" and length > 0) and
  .summary.passed == (.results.passed_checks | length) and
  (.results.passed_checks | group_by([.file_path, .resource]) |
    all(.[];
      all(.[]; .check_result.result == "PASSED") and
      (map(.check_id) | unique) == ["CKV_AWS_24", "CKV_AWS_25"]
    )
  )
)
