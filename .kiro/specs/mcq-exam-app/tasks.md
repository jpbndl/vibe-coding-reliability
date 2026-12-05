# Implementation Plan: MCQ Exam Application

## Overview

This plan implements a Laravel-based multiple-choice examination application with PostgreSQL database, file-based sessions, and CSRF protection. The implementation focuses on three core functions: question retrieval, answer submission, and score calculation. All tasks build incrementally toward a locally testable application that handles database failures gracefully and passes feature tests.

## Tasks

- [x] 1. Initialize Laravel project and configure PostgreSQL connection
  - Create new Laravel project
  - Configure `.env` with PostgreSQL connection (DB_CONNECTION=pgsql, DB_DATABASE=mcq_exam)
  - Set SESSION_DRIVER=file in `.env`
  - Verify database connectivity with `php artisan migrate:status`
  - _Requirements: 4.1, 5.3_

- [x] 2. Create database schema and models
  - [x] 2.1 Create questions table migration
    - Define migration with columns: id, prompt (TEXT NOT NULL), timestamps
    - _Requirements: 1.1, 1.2_
  
  - [x] 2.2 Create options table migration
    - Define migration with columns: id, question_id (foreign key with cascade delete), text (TEXT NOT NULL), is_correct (BOOLEAN NOT NULL DEFAULT false), timestamps
    - Add index on question_id
    - Add index on is_correct
    - _Requirements: 3.1, 3.4_
  
  - [x] 2.3 Create Question model
    - Define fillable fields: prompt
    - Define hasMany relationship to options
    - _Requirements: 1.1_
  
  - [x] 2.4 Create Option model
    - Define fillable fields: question_id, text, is_correct
    - Cast is_correct to boolean
    - Define belongsTo relationship to question
    - _Requirements: 3.1, 3.4_
  
  - [x] 2.5 Run migrations
    - Execute `php artisan migrate`
    - Verify tables created with `php artisan db:show`
    - _Requirements: 1.1, 3.4_

- [x] 3. Create exam seeder with 10 predefined questions
  - [x] 3.1 Implement ExamSeeder with question data
    - Create exactly 10 questions
    - Each question must have exactly 4 options
    - Exactly 1 option per question must have is_correct=true
    - Remaining 3 options must have is_correct=false
    - Use clear, varied subject matter for questions
    - _Requirements: 1.1, 1.2, 3.1_
  
  - [x] 3.2 Run seeder and verify data
    - Execute `php artisan db:seed --class=ExamSeeder`
    - Verify 10 questions created with 40 total options
    - Verify each question has exactly 1 correct option
    - _Requirements: 1.1, 1.2, 3.1_

- [x] 4. Checkpoint - Verify database setup
  - Ensure migrations and seeder completed successfully, ask the user if questions arise.

- [x] 5. Implement question retrieval endpoint
  - [x] 5.1 Create ExamController with show method
    - Define GET /exam route in web.php
    - Implement ExamController::show() to query questions with eager loading (with('options'))
    - Order questions by id ascending
    - Catch QueryException and return 503 response with error view
    - Log database errors with Log::error()
    - Handle empty question set (return 200 with message)
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_
  
  - [x] 5.2 Create exam display Blade view
    - Create resources/views/exam/show.blade.php
    - Display form with CSRF token
    - Render each question with radio buttons for 4 options
    - Include submit button
    - Handle empty state message
    - _Requirements: 1.2, 4.1_
  
  - [x] 5.3 Create service unavailable Blade view
    - Create resources/views/exam/unavailable.blade.php
    - Display user-friendly error message for 503 responses
    - _Requirements: 1.5, 2.6_

- [x] 6. Implement answer submission and scoring endpoint
  - [x] 6.1 Create submit method in ExamController
    - Define POST /exam/submit route in web.php
    - Implement ExamController::submit() to process form data
    - Extract submitted answers from request input
    - Query questions with options (eager loading)
    - Catch QueryException and return 503 response with error view
    - Log database errors with Log::error()
    - _Requirements: 2.1, 2.6_
  
  - [x] 6.2 Implement score calculation logic
    - Loop through all questions from database
    - For each question, check if answer submitted
    - Compare submitted option ID with correct option (is_correct=true)
    - Increment score for matches
    - Treat missing answers as incorrect (no increment)
    - Treat invalid option IDs as incorrect (no increment)
    - Calculate total question count
    - _Requirements: 2.2, 2.3, 3.1, 3.4, 3.5_
  
  - [x] 6.3 Create result display Blade view
    - Create resources/views/exam/result.blade.php
    - Display score in "X out of Y" format
    - Include link to retake exam (GET /exam)
    - _Requirements: 3.2, 3.3_

- [x] 7. Checkpoint - Test core functionality manually
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. Implement feature tests for question retrieval
  - [x] 8.1 Create ExamRetrievalTest feature test
    - Test: GET /exam displays all questions and options (status 200)
    - Test: GET /exam displays questions in consistent order (by id)
    - Test: GET /exam shows message when no questions exist (status 200)
    - Test: GET /exam returns 503 when database unreachable
    - Use in-memory SQLite or test database for isolation
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

- [x] 9. Implement feature tests for answer submission
  - [x] 9.1 Create AnswerSubmissionTest feature test
    - Test: POST /exam/submit with all correct answers returns full score (status 200)
    - Test: POST /exam/submit with partial correct answers returns partial score
    - Test: POST /exam/submit with all incorrect answers returns zero score
    - Test: POST /exam/submit with missing answers treats them as incorrect
    - Test: POST /exam/submit with invalid option IDs treats them as incorrect
    - Test: POST /exam/submit without CSRF token returns 419
    - Test: POST /exam/submit returns 503 when database unreachable
    - _Requirements: 2.1, 2.2, 2.3, 3.1, 3.2, 3.3, 4.1_

- [x] 10. Implement database tests for seeder correctness
  - [x] 10.1 Create ExamSeederTest feature test
    - Test: Seeder creates exactly 10 questions
    - Test: Each question has exactly 4 options
    - Test: Each question has exactly 1 option with is_correct=true
    - Test: All questions have non-empty prompts
    - Test: All options have non-empty text
    - _Requirements: 1.1, 1.2, 3.1_

- [x] 11. Implement session isolation test
  - [x] 11.1 Create ConcurrentSubmissionTest feature test
    - Test: Concurrent submissions with different sessions produce independent scores
    - Use Laravel's withSession() to simulate separate sessions
    - Verify Session A with correct answers gets full score
    - Verify Session B with incorrect answers gets zero score
    - _Requirements: 2.5, 3.5, 4.3, 4.4_

- [x] 12. Final checkpoint - Run full test suite and verify application
  - Run `php artisan test` and ensure all tests pass
  - Manually test complete exam flow in browser (GET /exam → POST /exam/submit → see result)
  - Verify CSRF protection works (form submission without token fails)
  - Verify database error handling (stop PostgreSQL, verify 503 responses with logged errors)
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- All tasks involve writing, modifying, or testing code for local development
- Database error handling uses try-catch with QueryException and explicit Log::error() calls
- Testing uses standard Laravel/PHPUnit (no additional test libraries)
- Session handling uses Laravel's default file driver (no external dependencies)
- CSRF protection uses Laravel's standard VerifyCsrfToken middleware (no customization)
- No AWS deployment, CloudWatch configuration, Apache logging setup, or k6 load testing in this task list
- Each test should use database transactions or in-memory SQLite for isolation
- Focus on correctness and testability over optimization

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1", "2.2"] },
    { "id": 2, "tasks": ["2.3", "2.4"] },
    { "id": 3, "tasks": ["2.5"] },
    { "id": 4, "tasks": ["3.1"] },
    { "id": 5, "tasks": ["3.2"] },
    { "id": 6, "tasks": ["4"] },
    { "id": 7, "tasks": ["5.1", "5.2", "5.3"] },
    { "id": 8, "tasks": ["6.1"] },
    { "id": 9, "tasks": ["6.2", "6.3"] },
    { "id": 10, "tasks": ["7"] },
    { "id": 11, "tasks": ["8.1", "9.1", "10.1", "11.1"] },
    { "id": 12, "tasks": ["12"] }
  ]
}
```
