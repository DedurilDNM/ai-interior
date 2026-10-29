# Data Contracts - MVP1

## Project
- id, name, style_id, status, created_at, updated_at

## UploadedPlan
- id, project_id, original_filename, file_path, file_type, uploaded_at

## ParsedPlan
- id, project_id, version, is_confirmed, data (rooms/walls/doors/windows/labels/scale)

## ProcessingJob
- id, project_id, type, status, progress, stage, error_message
