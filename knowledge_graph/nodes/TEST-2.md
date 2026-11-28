---
id: TEST-2
layer: test
title: Class id translation tests
attributes:
  author: llm
  review: pending
  status: implemented
  component:
  - detection
links:
- to: SR-4
  type: verifies
- to: SR-6
  type: verifies
sources:
- code:repo:tests/test_class_id_translation.py#test_yolo_class_id_translation
- code:repo:tests/test_class_id_translation.py#test_hailo_class_id_translation
- code:repo:tests/test_class_id_translation.py#test_rfdetr_class_id_no_translation
---

