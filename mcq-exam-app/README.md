# MCQ examination application

Laravel 10 + Blade + PostgreSQL application used as the workload target of the study. It has exactly three functions and no authentication, administration, timers or reporting.

| Route | Controller | Function |
|---|---|---|
| `GET /exam` | `ExamController@show` | Retrieve and display all predefined questions (ordered by id) with their 4 options, inside a form with a CSRF token |
| `POST /exam/submit` | `ExamController@submit` | Accept the answers and calculate the score from `options.is_correct` |
| — | `resources/views/exam/result.blade.php` | Present the score as `N out of 10` |

- **Database** (`database/migrations`): `questions(id, prompt, timestamps)` and `options(id, question_id → questions.id ON DELETE CASCADE, text, is_correct boolean, timestamps)`, indexed on `question_id` and `is_correct`.
- **Dataset** (`database/seeders/ExamSeeder.php`): 10 Network Administration questions, 4 options each, exactly one correct. The seeder truncates both tables first, so re-running it never duplicates data. The correct answers are visible in the seeder: the `correct` field is the zero-based option index.
- **Scoring:** a missing answer, or an option id that is not part of the question, counts as incorrect. Answers and scores are not stored.
- **Sessions:** standard Laravel file sessions (`SESSION_DRIVER=file`) and standard CSRF protection. Automated clients must keep the session cookie and send `_token`.
- **Errors:** a `QueryException` (database unreachable) is logged with `Log::error()` and returns HTTP 503 with `exam/unavailable.blade.php`.

## Local setup

Requires PHP 8.1 or newer (the server used 8.2.36), Composer and PostgreSQL.

```bash
composer install
cp .env.example .env        # set DB_USERNAME / DB_PASSWORD
php artisan key:generate
php artisan migrate
php artisan db:seed
php artisan serve           # http://127.0.0.1:8000/exam
```

## Automated tests

```bash
php artisan test
```

Standard PHPUnit feature tests, run against an isolated in-memory SQLite database (`phpunit.xml`): question retrieval, ordering, empty state, CSRF token present, scoring (all correct, all wrong, missing answers, invalid option ids), seeder counts and idempotency, and per-session score isolation. Result before publication: **19 passed (58 assertions)**.

Laravel turns off CSRF verification while running unit tests, so CSRF enforcement was checked with real HTTP requests against the deployed server: a POST without a token returned 419. Concurrency under load was tested separately with k6 (`../load-tests`).
