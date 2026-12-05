# Design Document: MCQ Exam Application

## Overview

This design document specifies the technical architecture for a simple web-based multiple-choice examination (MCQ) application built with Laravel (PHP), PostgreSQL, and Apache HTTP Server. The application serves as a research workload target for integrating service reliability monitoring into Vibe Coding using Amazon CloudWatch.

The application implements three core functions:
1. **Question retrieval** — Display all predefined examination questions with their answer options
2. **Answer submission** — Process a user's selected answers
3. **Score calculation and presentation** — Compute and display the examination result

The design prioritizes simplicity, observability, and concurrent workload compatibility. The application runs on a single Amazon EC2 instance hosting Apache HTTP Server with PHP-FPM, the Laravel application, and PostgreSQL database. It supports automated synthetic transactions (scripted HTTP requests simulating exam sessions) for load testing.

**Key Constraints:**
- No authentication, user management, admin interfaces, timers, queues, caches, or external services
- Standard Laravel session handling with file driver
- Standard Laravel CSRF protection
- Apache access logging configured for CloudWatch metric extraction
- Laravel error logging to file for 5xx responses

---

## Architecture

### System Architecture

The application follows a single-tier architecture deployed on one EC2 instance:

```
┌─────────────────────────────────────────────────────────────┐
│                     Amazon EC2 Instance                      │
│                    (Amazon Linux 2023)                       │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │            Apache HTTP Server (port 80)                 │ │
│  │                                                          │ │
│  │  - Receives HTTP requests                               │ │
│  │  - Logs access in custom format                         │ │
│  │  - Forwards to PHP-FPM via FastCGI                      │ │
│  └──────────────────┬───────────────────────────────────────┘ │
│                     │                                         │
│                     ▼                                         │
│  ┌────────────────────────────────────────────────────────┐ │
│  │                   PHP-FPM                                │ │
│  │                                                          │ │
│  │  - Multi-process model (concurrent request handling)    │ │
│  │  - Executes Laravel application logic                   │ │
│  └──────────────────┬───────────────────────────────────────┘ │
│                     │                                         │
│                     ▼                                         │
│  ┌────────────────────────────────────────────────────────┐ │
│  │            Laravel Application                           │ │
│  │                                                          │ │
│  │  - Routes: GET /exam, POST /exam/submit                 │ │
│  │  - Controllers: ExamController                          │ │
│  │  - Models: Question, Option                             │ │
│  │  - Views: Blade templates                               │ │
│  │  - Session: file driver                                 │ │
│  │  - CSRF: enabled (standard)                             │ │
│  └──────────────────┬───────────────────────────────────────┘ │
│                     │                                         │
│                     ▼                                         │
│  ┌────────────────────────────────────────────────────────┐ │
│  │               PostgreSQL Database                        │ │
│  │                                                          │ │
│  │  - Tables: questions, options                           │ │
│  │  - Persistent storage for exam content                  │ │
│  └────────────────────────────────────────────────────────┘ │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

**Concurrency Model:**
- Apache + PHP-FPM provide multi-process request handling
- Laravel file-based sessions isolate answer selections per session
- PostgreSQL handles concurrent queries from multiple PHP-FPM workers
- Each request is processed independently with session-scoped state

**Logging:**
- Apache access logs: custom format capturing timestamp, method, path, status, response time
- Laravel error logs: standard Laravel logging to `storage/logs/laravel.log` for application errors

---

## Components and Interfaces

### HTTP Endpoints

The application exposes exactly two endpoints:

#### 1. GET /exam

**Purpose:** Retrieve and display all examination questions

**Request:**
```
GET /exam HTTP/1.1
Host: <ec2-instance>
Cookie: laravel_session=<session-cookie>
```

**Response (Success):**
```
HTTP/1.1 200 OK
Content-Type: text/html

<!DOCTYPE html>
<html>
  <body>
    <form method="POST" action="/exam/submit">
      @csrf
      <!-- Question 1 -->
      <fieldset>
        <legend>Question 1 prompt text</legend>
        <input type="radio" name="question[1]" value="option_id_1"> Option 1 text
        <input type="radio" name="question[1]" value="option_id_2"> Option 2 text
        <input type="radio" name="question[1]" value="option_id_3"> Option 3 text
        <input type="radio" name="question[1]" value="option_id_4"> Option 4 text
      </fieldset>
      <!-- Repeat for all questions -->
      <button type="submit">Submit Answers</button>
    </form>
  </body>
</html>
```

**Response (No Questions Available):**
```
HTTP/1.1 200 OK
Content-Type: text/html

<!DOCTYPE html>
<html>
  <body>
    <p>No questions are available at this time.</p>
  </body>
</html>
```

**Response (Database Unreachable):**
```
HTTP/1.1 503 Service Unavailable
Content-Type: text/html

<!DOCTYPE html>
<html>
  <body>
    <p>Service temporarily unavailable. Please try again later.</p>
  </body>
</html>
```

**Controller Logic:**
1. Establish database connection
2. If database unreachable, return 503 response
3. Query all questions with associated options
4. If no questions found, return 200 with empty message
5. Order questions consistently (by id ascending)
6. Render Blade template with questions and CSRF token

---

#### 2. POST /exam/submit

**Purpose:** Accept answer submission, calculate score, display result

**Request:**
```
POST /exam/submit HTTP/1.1
Host: <ec2-instance>
Cookie: laravel_session=<session-cookie>
Content-Type: application/x-www-form-urlencoded

_token=<csrf-token>&question[1]=option_id_5&question[2]=option_id_9&...
```

**Request Format:**
- `_token`: Laravel CSRF token (required)
- `question[<question_id>]`: Selected option ID for each question
- Missing question IDs are treated as unanswered
- Invalid option IDs are ignored (treated as unanswered)

**Response (Success):**
```
HTTP/1.1 200 OK
Content-Type: text/html

<!DOCTYPE html>
<html>
  <body>
    <h1>Your Score: 7 out of 10</h1>
    <p>You answered 7 questions correctly.</p>
    <a href="/exam">Take another exam</a>
  </body>
</html>
```

**Response (Database Unreachable):**
```
HTTP/1.1 503 Service Unavailable
Content-Type: text/html

<!DOCTYPE html>
<html>
  <body>
    <p>Service temporarily unavailable. Please try again later.</p>
  </body>
</html>
```

**Controller Logic:**
1. Validate CSRF token (Laravel middleware)
2. Establish database connection
3. If database unreachable, return 503 response
4. Query all questions with their options (including `is_correct` flag)
5. For each question in the database:
   - If submitted answer array contains this question ID:
     - Retrieve the submitted option ID
     - Find the option with `is_correct = true` for this question
     - If submitted option ID matches the correct option ID, increment score
   - If no submission for this question, treat as incorrect (no increment)
6. Calculate total questions count
7. Render Blade template with score (correct_count out of total_count)

---

### Database Schema

#### Entity-Relationship Diagram

```mermaid
erDiagram
    questions ||--o{ options : has
    
    questions {
        bigint id PK
        text prompt
        timestamp created_at
        timestamp updated_at
    }
    
    options {
        bigint id PK
        bigint question_id FK
        text text
        boolean is_correct
        timestamp created_at
        timestamp updated_at
    }
```

#### Table: `questions`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | BIGINT | PRIMARY KEY, AUTO_INCREMENT | Unique question identifier |
| prompt | TEXT | NOT NULL | The question prompt text |
| created_at | TIMESTAMP | NULLABLE | Record creation timestamp |
| updated_at | TIMESTAMP | NULLABLE | Record update timestamp |

#### Table: `options`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | BIGINT | PRIMARY KEY, AUTO_INCREMENT | Unique option identifier |
| question_id | BIGINT | FOREIGN KEY REFERENCES questions(id) ON DELETE CASCADE, NOT NULL | Parent question ID |
| text | TEXT | NOT NULL | The option text |
| is_correct | BOOLEAN | NOT NULL, DEFAULT FALSE | Flag indicating if this is the correct answer |
| created_at | TIMESTAMP | NULLABLE | Record creation timestamp |
| updated_at | TIMESTAMP | NULLABLE | Record update timestamp |

**Schema Constraints:**
- Each question must have exactly four options (enforced by seeder)
- Exactly one option per question must have `is_correct = true` (enforced by seeder)
- Foreign key cascade: deleting a question deletes its options
- Questions are ordered by `id` ascending for consistent presentation

**Migration Notes:**
- Use Laravel migrations to create tables
- Use `unsignedBigInteger` for foreign keys
- Index `question_id` in options table for query performance
- Index `is_correct` in options table for scoring queries

---

### Application Layer Structure

#### Laravel Directory Structure

```
app/
├── Http/
│   ├── Controllers/
│   │   └── ExamController.php          # Handles GET /exam and POST /exam/submit
│   └── Middleware/
│       └── VerifyCsrfToken.php         # Standard Laravel CSRF (no customization)
├── Models/
│   ├── Question.php                     # Eloquent model for questions table
│   └── Option.php                       # Eloquent model for options table

resources/
├── views/
│   ├── exam/
│   │   ├── show.blade.php              # Display questions form
│   │   ├── result.blade.php            # Display score result
│   │   └── unavailable.blade.php       # 503 error page

routes/
└── web.php                              # Route definitions

database/
├── migrations/
│   ├── YYYY_MM_DD_create_questions_table.php
│   └── YYYY_MM_DD_create_options_table.php
└── seeders/
    └── ExamSeeder.php                   # Seed questions and options

config/
├── database.php                         # PostgreSQL connection config
├── session.php                          # SESSION_DRIVER=file
└── logging.php                          # Laravel error logging config

storage/
├── logs/
│   └── laravel.log                      # Application error log
└── framework/
    └── sessions/                        # File-based session storage
```

---

#### Component Descriptions

**ExamController.php**

```php
<?php

namespace App\Http\Controllers;

use App\Models\Question;
use App\Models\Option;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Database\QueryException;

class ExamController extends Controller
{
    /**
     * Display all examination questions.
     * 
     * GET /exam
     */
    public function show()
    {
        try {
            $questions = Question::with('options')
                ->orderBy('id', 'asc')
                ->get();
            
            if ($questions->isEmpty()) {
                return view('exam.show', ['questions' => [], 'message' => 'No questions are available at this time.']);
            }
            
            return view('exam.show', ['questions' => $questions, 'message' => null]);
            
        } catch (QueryException $e) {
            return response()->view('exam.unavailable', [], 503);
        }
    }
    
    /**
     * Process answer submission and display score.
     * 
     * POST /exam/submit
     */
    public function submit(Request $request)
    {
        try {
            // Retrieve all questions with their options
            $questions = Question::with('options')->orderBy('id', 'asc')->get();
            
            // Extract submitted answers from request
            $submittedAnswers = $request->input('question', []);
            
            // Calculate score
            $correctCount = 0;
            $totalCount = $questions->count();
            
            foreach ($questions as $question) {
                // Check if this question was answered
                if (isset($submittedAnswers[$question->id])) {
                    $submittedOptionId = $submittedAnswers[$question->id];
                    
                    // Find the correct option for this question
                    $correctOption = $question->options->firstWhere('is_correct', true);
                    
                    // Compare submitted option with correct option
                    if ($correctOption && $submittedOptionId == $correctOption->id) {
                        $correctCount++;
                    }
                }
                // If question not answered, treat as incorrect (no increment)
            }
            
            return view('exam.result', [
                'correctCount' => $correctCount,
                'totalCount' => $totalCount
            ]);
            
        } catch (QueryException $e) {
            return response()->view('exam.unavailable', [], 503);
        }
    }
}
```

**Question.php (Model)**

```php
<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class Question extends Model
{
    protected $fillable = ['prompt'];
    
    /**
     * A question has many options.
     */
    public function options()
    {
        return $this->hasMany(Option::class);
    }
}
```

**Option.php (Model)**

```php
<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class Option extends Model
{
    protected $fillable = ['question_id', 'text', 'is_correct'];
    
    protected $casts = [
        'is_correct' => 'boolean',
    ];
    
    /**
     * An option belongs to a question.
     */
    public function question()
    {
        return $this->belongsTo(Question::class);
    }
}
```

**web.php (Routes)**

```php
<?php

use Illuminate\Support\Facades\Route;
use App\Http\Controllers\ExamController;

Route::get('/exam', [ExamController::class, 'show'])->name('exam.show');
Route::post('/exam/submit', [ExamController::class, 'submit'])->name('exam.submit');
```

---

## Data Models

### Question Model

**Attributes:**
- `id` (integer): Primary key
- `prompt` (string): The question text
- `created_at` (timestamp): Creation timestamp
- `updated_at` (timestamp): Update timestamp

**Relationships:**
- `options()`: One-to-many relationship with Option model (one question has many options)

**Business Rules:**
- Each question must have exactly four options (enforced by seeder)
- Exactly one option must be marked as correct (enforced by seeder)

---

### Option Model

**Attributes:**
- `id` (integer): Primary key
- `question_id` (integer): Foreign key to questions table
- `text` (string): The option text
- `is_correct` (boolean): Flag indicating correctness (default: false)
- `created_at` (timestamp): Creation timestamp
- `updated_at` (timestamp): Update timestamp

**Relationships:**
- `question()`: Many-to-one relationship with Question model (each option belongs to one question)

**Business Rules:**
- Each question must have exactly one option with `is_correct = true`
- Options are displayed in insertion order (by id)

---

## Request/Response Flow

### Question Retrieval Flow (GET /exam)

```mermaid
sequenceDiagram
    participant Client
    participant Apache
    participant PHP-FPM
    participant Laravel
    participant PostgreSQL

    Client->>Apache: GET /exam
    Apache->>PHP-FPM: Forward request (FastCGI)
    PHP-FPM->>Laravel: Execute application
    Laravel->>Laravel: Verify CSRF token (GET = no token required)
    Laravel->>Laravel: Create/restore session (file driver)
    
    alt Database reachable
        Laravel->>PostgreSQL: SELECT * FROM questions ORDER BY id
        PostgreSQL-->>Laravel: Question records
        Laravel->>PostgreSQL: SELECT * FROM options WHERE question_id IN (...)
        PostgreSQL-->>Laravel: Option records
        
        alt Questions exist
            Laravel->>Laravel: Render exam.show with questions
            Laravel-->>PHP-FPM: 200 OK (HTML with form + CSRF token)
        else No questions
            Laravel->>Laravel: Render exam.show with empty message
            Laravel-->>PHP-FPM: 200 OK (HTML with message)
        end
        
    else Database unreachable
        Laravel->>Laravel: Catch QueryException
        Laravel->>Laravel: Render exam.unavailable
        Laravel-->>PHP-FPM: 503 Service Unavailable
    end
    
    PHP-FPM-->>Apache: HTTP response
    Apache->>Apache: Log access (timestamp, method, path, status, response time)
    Apache-->>Client: HTTP response
```

---

### Answer Submission Flow (POST /exam/submit)

```mermaid
sequenceDiagram
    participant Client
    participant Apache
    participant PHP-FPM
    participant Laravel
    participant PostgreSQL

    Client->>Apache: POST /exam/submit (form data + CSRF token)
    Apache->>PHP-FPM: Forward request (FastCGI)
    PHP-FPM->>Laravel: Execute application
    Laravel->>Laravel: Verify CSRF token (VerifyCsrfToken middleware)
    
    alt CSRF token invalid
        Laravel-->>PHP-FPM: 419 Page Expired
        PHP-FPM-->>Apache: 419 response
        Apache-->>Client: 419 Page Expired
    else CSRF token valid
        Laravel->>Laravel: Restore session (file driver)
        
        alt Database reachable
            Laravel->>PostgreSQL: SELECT * FROM questions WITH options ORDER BY id
            PostgreSQL-->>Laravel: Question + Option records
            
            Laravel->>Laravel: Extract submitted answers from request
            Laravel->>Laravel: Loop through questions
            
            loop For each question
                alt Answer submitted for this question
                    Laravel->>Laravel: Get submitted option ID
                    Laravel->>Laravel: Find correct option (is_correct = true)
                    
                    alt Submitted option matches correct option
                        Laravel->>Laravel: Increment score
                    else Submitted option incorrect
                        Laravel->>Laravel: No score increment
                    end
                    
                else No answer submitted
                    Laravel->>Laravel: Treat as incorrect (no increment)
                end
            end
            
            Laravel->>Laravel: Calculate total questions
            Laravel->>Laravel: Render exam.result with score
            Laravel-->>PHP-FPM: 200 OK (HTML with score)
            
        else Database unreachable
            Laravel->>Laravel: Catch QueryException
            Laravel->>Laravel: Render exam.unavailable
            Laravel-->>PHP-FPM: 503 Service Unavailable
        end
        
        PHP-FPM-->>Apache: HTTP response
        Apache->>Apache: Log access (timestamp, method, path, status, response time)
        Apache-->>Client: HTTP response
    end
```

---

## Session and CSRF Handling

### Session Management

**Configuration:**
- **SESSION_DRIVER:** `file`
- **Session storage location:** `storage/framework/sessions/`
- **Session lifetime:** 120 minutes (default Laravel)
- **Session cookie name:** `laravel_session`

**Session Flow:**
1. Client makes first request to GET /exam
2. Laravel creates a new session file in `storage/framework/sessions/`
3. Laravel returns `Set-Cookie: laravel_session=<session-id>` header
4. Client includes session cookie in subsequent requests
5. Laravel restores session state from session file
6. Answer selections and CSRF tokens are session-scoped

**Session Isolation:**
- Each synthetic transaction obtains its own session cookie
- Concurrent requests with different session cookies operate independently
- Session state is not shared between transactions
- Score calculation is isolated per session (no cross-session interference)

**File Driver Characteristics:**
- Simple, local file-based storage
- No external dependencies (Redis, Memcached, database)
- Suitable for single-instance deployment
- PHP-FPM workers use file locking for concurrent access

---

### CSRF Protection

**Configuration:**
- Standard Laravel CSRF protection enabled (no exclusions)
- CSRF token stored in session
- Token validated via `VerifyCsrfToken` middleware

**CSRF Flow:**
1. GET /exam response includes hidden `_token` field in form:
   ```html
   <input type="hidden" name="_token" value="{{ csrf_token() }}">
   ```
2. Client submits form with `_token` in POST body
3. Laravel middleware verifies `_token` matches session token
4. If valid: proceed to controller logic
5. If invalid: return 419 Page Expired response

**Synthetic Transaction Support:**
- Synthetic scripts must:
  1. Send GET /exam to obtain session cookie
  2. Parse HTML to extract CSRF token from hidden input
  3. Include both session cookie and CSRF token in POST /exam/submit
- Example pseudocode:
  ```
  response = GET /exam (obtain laravel_session cookie)
  csrf_token = parse_html(response.body, 'input[name="_token"]')
  POST /exam/submit with Cookie=laravel_session, Body=_token=csrf_token&question[1]=...
  ```

---

## Error Handling

### Database Connection Failures

**Scenario:** PostgreSQL is unreachable or connection times out

**Detection:**
- Laravel throws `Illuminate\Database\QueryException` on query execution failure
- Controller catches exception in try-catch block

**Response:**
- HTTP Status: 503 Service Unavailable
- Body: User-readable HTML error page
- Example:
  ```html
  <!DOCTYPE html>
  <html>
    <body>
      <h1>Service Temporarily Unavailable</h1>
      <p>The service is currently unavailable. Please try again later.</p>
    </body>
  </html>
  ```

**Logging:**
- Laravel automatically logs QueryException to `storage/logs/laravel.log`
- Log entry includes stack trace and exception message
- Apache logs 503 response in access log

**Implementation:**
```php
try {
    $questions = Question::with('options')->get();
    // ... proceed with logic
} catch (QueryException $e) {
    // Log exception (Laravel handles automatically)
    return response()->view('exam.unavailable', [], 503);
}
```

---

### Invalid Input Handling

**Scenario:** Submission contains invalid option IDs or missing answers

**Handling:**
- **Invalid option IDs:** Silently ignored, treated as unanswered (no error response)
- **Missing question answers:** Treated as incorrect, score not incremented
- **Malformed request body:** Laravel's request validation handles gracefully (returns 422 or 400)

**Rationale:** Requirements specify graceful degradation for incomplete submissions

---

### CSRF Token Failures

**Scenario:** CSRF token missing or invalid in POST request

**Detection:**
- Laravel `VerifyCsrfToken` middleware intercepts request
- Compares submitted `_token` with session token

**Response:**
- HTTP Status: 419 Page Expired
- Body: Default Laravel 419 error page
- Logged as warning in Laravel log

**Mitigation for Synthetic Transactions:**
- Ensure scripts extract and submit CSRF token correctly
- Include session cookie in all requests after initial GET

---

### Apache and PHP-FPM Error Handling

**PHP Fatal Errors:**
- PHP-FPM catches fatal errors
- Returns HTTP 500 Internal Server Error
- Laravel logs error to `storage/logs/laravel.log`

**Apache Configuration Errors:**
- Apache configuration is static and validated before deployment
- Misconfiguration prevents Apache from starting (not a runtime error)

---

## Apache Logging Configuration

### Access Log Format

**Purpose:** Capture request metadata for CloudWatch metric extraction (synthetic transaction response time, success rate, etc.)

**Configuration:**
Add to Apache configuration file (e.g., `/etc/httpd/conf/httpd.conf` or site-specific `.conf`):

```apache
LogFormat "%t %m %U %>s %D" mcq_access
CustomLog /var/log/httpd/mcq_access.log mcq_access
```

**Format Breakdown:**

| Token | Description | Example |
|-------|-------------|---------|
| `%t` | Timestamp (common log format) | `[21/May/2024:14:35:22 +0000]` |
| `%m` | HTTP method | `GET` or `POST` |
| `%U` | URL path (without query string) | `/exam` or `/exam/submit` |
| `%>s` | Final HTTP status code | `200`, `503`, `419` |
| `%D` | Response time in microseconds | `125000` (125ms) |

**Example Log Entry:**
```
[21/May/2024:14:35:22 +0000] GET /exam 200 42000
[21/May/2024:14:35:25 +0000] POST /exam/submit 200 185000
[21/May/2024:14:35:30 +0000] GET /exam 503 1200
```

**Usage:**
- CloudWatch Agent will tail `/var/log/httpd/mcq_access.log`
- Metric filters extract response time (`%D`) for latency metrics
- Status code (`%>s`) used for success rate (2xx/3xx) and error rate (5xx)
- Path (`%U`) distinguishes retrieval vs. submission operations

---

### Laravel Error Logging

**Configuration:**
- **Log channel:** `single` (single file)
- **Log file:** `storage/logs/laravel.log`
- **Log level:** `error` (capture errors and above)

**Configuration File (`config/logging.php`):**
```php
'channels' => [
    'single' => [
        'driver' => 'single',
        'path' => storage_path('logs/laravel.log'),
        'level' => 'error',
    ],
],

'default' => env('LOG_CHANNEL', 'single'),
```

**Logged Events:**
- Database connection failures (QueryException)
- Uncaught application exceptions
- PHP fatal errors
- 5xx responses

**Example Log Entry:**
```
[2024-05-21 14:35:30] production.ERROR: SQLSTATE[08006] [7] could not connect to server: Connection refused
  Is the server running on host "localhost" (127.0.0.1) and accepting TCP/IP connections on port 5432?
  {"exception":"[object] (Illuminate\\Database\\QueryException(code: 7): ...)"}
```

**Usage:**
- CloudWatch Agent tails `storage/logs/laravel.log`
- Metric filters count ERROR-level entries for application error rate
- Log insights provide error analysis and troubleshooting

---

## Testing Strategy

### Testing Approach

This application uses **standard Laravel/PHPUnit unit and feature tests** to verify core functionality. Property-based testing is not applicable for this workload target, as:
- The application is a simple CRUD-style interface with deterministic logic
- Testing focuses on integration with infrastructure (database, sessions, HTTP)
- Concurrent workload testing will be conducted separately using k6 load testing tool

**Test Types:**
1. **Unit Tests:** Verify individual model and controller methods in isolation
2. **Feature Tests:** Verify full HTTP request/response cycles with database interaction
3. **Database Tests:** Verify schema constraints and seeder correctness

**Testing Goals:**
- Ensure correct retrieval of questions from database
- Verify score calculation logic against `is_correct` flag
- Validate error handling for database failures
- Confirm session and CSRF protection behavior
- Verify seeder creates valid exam data (4 options, 1 correct per question)

---

### Unit Tests

#### Question Model Tests

**Test File:** `tests/Unit/QuestionTest.php`

**Test Cases:**
1. **test_question_has_options_relationship**
   - Create a question with options
   - Assert `$question->options` returns a collection
   - Assert collection contains expected options

2. **test_question_has_exactly_one_correct_option**
   - Create a question with 4 options (1 correct)
   - Assert `$question->options->where('is_correct', true)->count() === 1`

---

#### Option Model Tests

**Test File:** `tests/Unit/OptionTest.php`

**Test Cases:**
1. **test_option_belongs_to_question**
   - Create an option
   - Assert `$option->question` returns the parent question

2. **test_is_correct_casts_to_boolean**
   - Create an option with `is_correct = 1`
   - Assert `$option->is_correct === true` (boolean type)

---

### Feature Tests

#### Exam Retrieval Tests

**Test File:** `tests/Feature/ExamRetrievalTest.php`

**Test Cases:**
1. **test_exam_page_displays_all_questions**
   - Seed database with 3 questions (12 options total)
   - Send `GET /exam`
   - Assert response status is 200
   - Assert response contains all question prompts
   - Assert response contains all option texts
   - Assert response contains CSRF token

2. **test_exam_page_displays_questions_in_order**
   - Seed questions with IDs 1, 2, 3
   - Send `GET /exam`
   - Assert questions appear in HTML in order 1, 2, 3

3. **test_exam_page_shows_message_when_no_questions**
   - Empty database (no questions)
   - Send `GET /exam`
   - Assert response status is 200
   - Assert response contains "No questions are available"

4. **test_exam_page_returns_503_when_database_unreachable**
   - Mock database connection failure (stop PostgreSQL or use mock)
   - Send `GET /exam`
   - Assert response status is 503
   - Assert response contains "Service temporarily unavailable"

---

#### Answer Submission Tests

**Test File:** `tests/Feature/AnswerSubmissionTest.php`

**Test Cases:**
1. **test_submit_all_correct_answers_returns_full_score**
   - Seed 3 questions
   - Identify correct option for each question
   - Send `POST /exam/submit` with all correct answers
   - Assert response status is 200
   - Assert response contains "3 out of 3"

2. **test_submit_some_correct_answers_returns_partial_score**
   - Seed 3 questions
   - Submit 2 correct answers, 1 incorrect answer
   - Assert response contains "2 out of 3"

3. **test_submit_all_incorrect_answers_returns_zero_score**
   - Seed 3 questions
   - Submit all incorrect answers
   - Assert response contains "0 out of 3"

4. **test_submit_missing_answers_treats_as_incorrect**
   - Seed 3 questions
   - Submit answers for only 2 questions (omit 1)
   - Assert score reflects missing answer as incorrect
   - Example: 2 correct submitted = "2 out of 3" (missing treated as 0)

5. **test_submit_invalid_option_id_treats_as_incorrect**
   - Seed 3 questions
   - Submit 2 valid answers, 1 invalid option ID (e.g., 9999)
   - Assert score reflects invalid answer as incorrect
   - Example: 2 correct + 1 invalid = "2 out of 3"

6. **test_submit_without_csrf_token_returns_419**
   - Send `POST /exam/submit` without `_token` field
   - Assert response status is 419

7. **test_submit_returns_503_when_database_unreachable**
   - Mock database connection failure
   - Send `POST /exam/submit`
   - Assert response status is 503

---

#### Concurrent Submission Tests

**Test File:** `tests/Feature/ConcurrentSubmissionTest.php`

**Test Cases:**
1. **test_concurrent_submissions_produce_independent_scores**
   - Seed 3 questions
   - Simulate 2 concurrent requests with different sessions:
     - Session A: submit all correct answers
     - Session B: submit all incorrect answers
   - Assert Session A receives "3 out of 3"
   - Assert Session B receives "0 out of 3"
   - Verify no cross-contamination of scores

**Implementation Note:** Use Laravel's `withSession()` method to simulate separate sessions in parallel test assertions.

---

### Database Tests

#### Schema Tests

**Test File:** `tests/Feature/DatabaseSchemaTest.php`

**Test Cases:**
1. **test_questions_table_exists**
   - Assert `questions` table exists in database
   - Assert table has columns: `id`, `prompt`, `created_at`, `updated_at`

2. **test_options_table_exists**
   - Assert `options` table exists in database
   - Assert table has columns: `id`, `question_id`, `text`, `is_correct`, `created_at`, `updated_at`

3. **test_options_foreign_key_cascade_delete**
   - Create a question with options
   - Delete the question
   - Assert all associated options are also deleted

---

#### Seeder Tests

**Test File:** `tests/Feature/ExamSeederTest.php`

**Test Cases:**
1. **test_seeder_creates_questions_with_four_options**
   - Run seeder
   - For each question in database:
     - Assert question has exactly 4 options

2. **test_seeder_creates_exactly_one_correct_option_per_question**
   - Run seeder
   - For each question in database:
     - Assert exactly 1 option has `is_correct = true`
     - Assert exactly 3 options have `is_correct = false`

3. **test_seeder_creates_valid_exam_data**
   - Run seeder
   - Assert at least 1 question exists
   - Assert all questions have non-empty prompts
   - Assert all options have non-empty text

---

### Test Execution

**Run all tests:**
```bash
php artisan test
```

**Run specific test suite:**
```bash
php artisan test --testsuite=Unit
php artisan test --testsuite=Feature
```

**Run with coverage (optional):**
```bash
php artisan test --coverage
```

**Test Database:**
- Use in-memory SQLite or dedicated PostgreSQL test database
- Configure in `phpunit.xml`:
  ```xml
  <env name="DB_CONNECTION" value="sqlite"/>
  <env name="DB_DATABASE" value=":memory:"/>
  ```

---

### Out of Scope Testing

**The following are explicitly excluded from this testing strategy:**

1. **Concurrent workload testing:** Conducted separately using k6 load testing tool (not part of Laravel test suite)
2. **CloudWatch monitoring configuration:** Monitoring setup is separate from application testing
3. **Infrastructure provisioning tests:** EC2 instance setup and Apache configuration are deployment concerns
4. **Synthetic transaction scripts:** Synthetic monitoring will be configured via CloudWatch Synthetics (separate from application tests)

---

## Implementation Notes

### Deployment Checklist

1. **Environment Configuration:**
   - Set `SESSION_DRIVER=file` in `.env`
   - Configure PostgreSQL connection in `.env`
   - Set `APP_ENV=production`

2. **Apache Configuration:**
   - Add custom log format `mcq_access` to Apache config
   - Configure `CustomLog` directive pointing to `/var/log/httpd/mcq_access.log`
   - Ensure PHP-FPM integration is configured (FastCGI)

3. **Database Setup:**
   - Run migrations: `php artisan migrate`
   - Run seeder: `php artisan db:seed --class=ExamSeeder`
   - Verify seeder created valid data (4 options per question, 1 correct)

4. **Permissions:**
   - Set `storage/logs/` and `storage/framework/sessions/` writable by Apache user
   - Ensure Apache can read application files

5. **Testing:**
   - Run test suite: `php artisan test`
   - Verify all tests pass before deployment
   - Manually test GET /exam and POST /exam/submit via browser

6. **Logging Verification:**
   - Send test requests to `/exam` and `/exam/submit`
   - Verify Apache logs entries in `/var/log/httpd/mcq_access.log`
   - Verify Laravel logs errors in `storage/logs/laravel.log`

---

### Seeder Implementation Guidance

**File:** `database/seeders/ExamSeeder.php`

**Requirements:**
- Create at least 10 questions
- Each question must have exactly 4 options
- Exactly 1 option per question must have `is_correct = true`
- Remaining 3 options must have `is_correct = false`

**Example Seeder Structure:**
```php
<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use App\Models\Question;
use App\Models\Option;

class ExamSeeder extends Seeder
{
    public function run()
    {
        $examData = [
            [
                'prompt' => 'What is the capital of France?',
                'options' => [
                    ['text' => 'London', 'is_correct' => false],
                    ['text' => 'Paris', 'is_correct' => true],
                    ['text' => 'Berlin', 'is_correct' => false],
                    ['text' => 'Madrid', 'is_correct' => false],
                ],
            ],
            // ... 9 more questions
        ];

        foreach ($examData as $questionData) {
            $question = Question::create([
                'prompt' => $questionData['prompt'],
            ]);

            foreach ($questionData['options'] as $optionData) {
                Option::create([
                    'question_id' => $question->id,
                    'text' => $optionData['text'],
                    'is_correct' => $optionData['is_correct'],
                ]);
            }
        }
    }
}
```

---

### Session File Cleanup

**Issue:** File-based sessions accumulate over time

**Solution:**
- Laravel automatically cleans expired sessions via `session:gc` command
- Configure cron job to run garbage collection:
  ```bash
  # /etc/crontab
  0 * * * * php /path/to/artisan session:gc
  ```
- Alternatively, rely on Laravel's probabilistic cleanup (default behavior)

---

### Performance Considerations

**Database Query Optimization:**
- Use eager loading (`with('options')`) to prevent N+1 queries
- Index `question_id` in options table for efficient joins
- Index `is_correct` in options table for scoring queries

**Apache + PHP-FPM Tuning:**
- Configure PHP-FPM pool size based on expected concurrent load
- Example: `pm.max_children = 20` for moderate load
- Monitor PHP-FPM metrics during load testing

**PostgreSQL Connection Pooling:**
- Not required for single-instance deployment
- Monitor connection count under load
- Adjust `max_connections` in PostgreSQL if needed

---

## Requirements Traceability

| Requirement | Design Component | Implementation |
|-------------|------------------|----------------|
| 1.1 - Retrieve all questions in single response | GET /exam endpoint | ExamController::show() queries all questions with options |
| 1.2 - Present each question with four options | Blade template | exam.show.blade.php renders all questions and options |
| 1.3 - Consistent question order | Query ordering | `orderBy('id', 'asc')` in controller |
| 1.4 - Empty question list handling | Controller logic + view | Return 200 with message when no questions |
| 1.5 - Database unreachable handling | Exception handling | Catch QueryException, return 503 |
| 2.1 - Accept submission with selected options | POST /exam/submit | ExamController::submit() processes form data |
| 2.2 - Missing answers treated as incorrect | Scoring logic | Loop checks for `isset($submittedAnswers[$question->id])` |
| 2.3 - Invalid option IDs ignored | Scoring logic | Comparison fails if ID doesn't match, treated as incorrect |
| 2.4 - No authentication required | Routes | No auth middleware on routes |
| 2.5 - Concurrent submission support | Architecture | PHP-FPM multi-process + file sessions + per-session scoring |
| 2.6 - Database unreachable handling | Exception handling | Catch QueryException, return 503 |
| 3.1 - Score calculation by comparison | Scoring logic | Compare submitted option ID with correct option (is_correct = true) |
| 3.2 - Score format "X out of Y" | View template | exam.result.blade.php displays "{{ $correctCount }} out of {{ $totalCount }}" |
| 3.3 - Score in POST response | Controller flow | Render result view in same response |
| 3.4 - Score from database data | Scoring logic | Query options with is_correct flag from database |
| 3.5 - Independent concurrent score calculation | Session isolation | Each request queries database independently with session-scoped state |
| 4.1 - Laravel session and CSRF support | Configuration | SESSION_DRIVER=file, VerifyCsrfToken middleware |
| 4.2 - Synthetic transaction support | Endpoints + CSRF | GET /exam provides CSRF token, POST /exam/submit validates |
| 4.3 - Concurrent synthetic transaction support | Architecture | PHP-FPM + file sessions + independent request processing |
| 4.4 - Session isolation | Session handling | Each session cookie maps to unique session file |
| 5.1 - Apache access logs with response time | Apache config | Custom LogFormat with %t %m %U %>s %D |
| 5.2 - Application error logs for 5xx | Laravel logging | Log to storage/logs/laravel.log on exceptions |
| 5.3 - Single EC2 instance architecture | Deployment | All components on one instance, no external services |

---

## Conclusion

This design provides a complete technical specification for the MCQ exam application, addressing all functional requirements with a simple, observable, and testable architecture. The application uses standard Laravel patterns, minimizes external dependencies, and supports concurrent workload testing through Apache + PHP-FPM multi-process handling and file-based session isolation.

Key design decisions prioritize research objectives:
- Custom Apache access log format enables CloudWatch metric extraction
- Laravel error logging provides application-level error monitoring
- Simplified database schema (is_correct flag) streamlines scoring logic
- Standard Laravel testing (PHPUnit) verifies core functionality
- Single-instance deployment reduces infrastructure complexity

The design is ready for implementation and subsequent integration with Amazon CloudWatch monitoring infrastructure.
