---
id: TEST-9
layer: test
title: Web API tests
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - web_ui
links:
- to: SR-14
  type: verifies
- to: SR-15
  type: verifies
- to: SR-12
  type: verifies
- to: SR-11
  type: verifies
- to: SR-16
  type: verifies
- to: SR-17
  type: verifies
- to: SR-13
  type: verifies
- to: SR-10
  type: verifies
- to: SR-9
  type: verifies
- to: SR-24
  type: verifies
- to: CODE-10
  type: verifies
- to: SR-34
  type: verifies
- to: SR-37
  type: verifies
- to: SR-38
  type: verifies
- to: SR-137
  type: verifies
- to: SR-138
  type: verifies
sources:
- code:repo:tests/test_web_api.py#test_detections_are_listed_oldest_or_newest_first_across_zones
- code:repo:tests/test_web_api.py#test_max_stored_detections_is_saved_and_the_oldest_are_deleted
- code:repo:tests/test_web_api.py#test_detections_are_capped_at_half_of_the_space_free_for_them
- code:repo:tests/test_web_api.py#test_create_zone_with_existing_name_is_conflict
- code:repo:tests/test_web_api.py#test_threshold_outside_zero_to_one_is_rejected
- code:repo:tests/test_web_api.py#test_stats_with_empty_sqlite_returns_empty_list
- code:repo:tests/test_web_api.py#test_detections_list_snapshots_with_filters
- code:repo:tests/test_web_api.py#test_save_clip_writes_the_last_seconds_of_the_clip_buffer
- code:repo:tests/test_web_api.py#test_only_the_newest_five_clips_are_kept_and_downloadable
- code:repo:tests/test_web_api.py#test_event_stream_sends_first_chunk_before_any_event
- code:repo:tests/test_web_api.py#test_noise_devices_include_the_dummy_device
- code:repo:tests/test_web_api.py#test_perspective_with_three_corners_or_missing_edge_is_rejected
- code:repo:tests/test_web_api.py#test_pairing_through_the_api_shows_owner_and_device
---

