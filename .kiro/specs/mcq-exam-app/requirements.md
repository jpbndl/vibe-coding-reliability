# Requirements Document

## Introduction

This document specifies the requirements for a simple web-based multiple-choice examination (MCQ) application. The application is a workload target for a research case study titled "Service Degradation Detection in Vibe Coding Using Synthetic Transactions and Infrastructure Metrics." It is not a production exam platform.

The application exposes three functions: retrieving and presenting predefined examination questions, accepting and processing answer submissions, and computing and displaying examination scores. All design decisions prioritize simplicity, concurrent workload compatibility, and observability via Amazon CloudWatch.

## Glossary

- **Application**: The Laravel-based web application running on Amazon EC2 behind Apache HTTP Server.
- **Question**: A predefined multiple-choice item stored in PostgreSQL, consisting of a prompt and a fixed set of answer options.
- **Option**: A single candidate answer belonging to a Question. Each Question has exactly four Options.
- **Correct_Option**: The Option designated as the correct answer for its Question.
- **Exam_Session**: A grouping of a submitted answer set for one full pass through all Questions. Each Exam_Session may use a standard Laravel session cookie and CSRF token to satisfy framework security requirements; answer selections and score results are isolated per session.
- **Submission**: An HTTP POST request carrying a user's selected Option for every Question in the Question_Set.
- **Score**: The count of correct answers in a Submission, expressed as a fraction of the total number of Questions.
- **Question_Set**: The complete collection of Questions available for a single exam pass.
- **Response_Time**: The elapsed wall-clock time between the Application receiving an HTTP request and returning the complete HTTP response.
- **Synthetic_Transaction**: A scripted sequence of HTTP requests that simulates a full exam session end-to-end without human interaction. A Synthetic_Transaction MAY include steps to obtain any cookies and CSRF tokens required by the Application before submitting answers.

## Requirements

### Requirement 1: Question Retrieval

**User Story:** As an exam taker, I want to retrieve and view all examination questions with their answer options, so that I can read and respond to each question.

#### Acceptance Criteria

1. WHEN the Application receives an HTTP GET request to the exam start endpoint, THE Application SHALL retrieve all Questions and their associated Options from the database and return them in a single HTTP response.
2. THE Application SHALL present each Question with its prompt text and all four of its Options.
3. THE Application SHALL present all Questions in a consistent, deterministic order across requests.
4. WHEN the database returns zero Questions, THE Application SHALL return an HTTP 200 response with an empty question list and a user-readable message indicating no questions are available.
5. IF the database is unreachable during question retrieval, THEN THE Application SHALL return an HTTP 503 response with a user-readable error message.

---

### Requirement 2: Answer Submission

**User Story:** As an exam taker, I want to submit my selected answers for all questions in a single request, so that my responses can be processed and scored.

#### Acceptance Criteria

1. WHEN the Application receives an HTTP POST request to the submission endpoint containing one selected Option identifier per Question, THE Application SHALL accept the Submission and proceed to score calculation.
2. WHEN a Submission omits an Option selection for one or more Questions, THE Application SHALL treat the missing answers as incorrect during scoring and proceed without returning an error.
3. WHEN a Submission contains an Option identifier that does not correspond to any Option in the Question_Set, THE Application SHALL ignore the unrecognized identifier and treat the affected Question as unanswered.
4. THE Application SHALL process a Submission without requiring any authenticated identity.
5. THE Application SHALL accept Submissions that arrive concurrently from multiple clients without corrupting score results for any individual Submission.
6. IF the database is unreachable during Submission processing, THEN THE Application SHALL return an HTTP 503 response with a user-readable error message.

---

### Requirement 3: Score Calculation and Presentation

**User Story:** As an exam taker, I want to see my examination score immediately after submitting my answers, so that I know how many questions I answered correctly.

#### Acceptance Criteria

1. WHEN a Submission is processed, THE Application SHALL calculate the Score by comparing each submitted Option against the Correct_Option for the corresponding Question.
2. THE Application SHALL present the Score as the number of correct answers and the total number of Questions (for example, "7 out of 10").
3. THE Application SHALL present the Score in the HTTP response to the same POST request that carried the Submission, without requiring an additional page load.
4. THE Application SHALL calculate the Score using only the Question and Option data stored in the database, with no hardcoded answer values in application code.
5. WHEN two concurrent Submissions are processed simultaneously, THE Application SHALL calculate each Score independently so that the result of one Submission does not affect the result of the other.

---

### Requirement 4: Session Isolation and Concurrency Support

**User Story:** As a researcher running synthetic load tests, I want the application to handle concurrent scripted exam sessions with isolated results, so that workload results are reliable and reproducible.

#### Acceptance Criteria

1. THE Application SHALL allow standard Laravel session handling and CSRF protection, including the use of session cookies and CSRF tokens, for all exam endpoints.
2. THE Application SHALL accept Synthetic_Transactions that consist of HTTP requests to retrieve questions and submit answers — including any steps required to obtain session cookies and CSRF tokens — and produce a valid Score response for each.
3. WHEN the Application receives concurrent Synthetic_Transactions, THE Application SHALL process each transaction independently so that concurrent execution produces the same Score for a given answer set as sequential execution would.
4. THE Application SHALL ensure that the answer selections and Score calculation of one Exam_Session are not affected by any other concurrent Exam_Session.

---

### Requirement 5: Observability Instrumentation

**User Story:** As a researcher, I want the application to produce logs that support measurement of synthetic transaction response time, synthetic transaction success rate, application error rate, CPU utilization, and memory utilization, so that these five metrics can be collected and analyzed via Amazon CloudWatch.

#### Acceptance Criteria

1. THE Application SHALL emit HTTP access logs via Apache HTTP Server in a format that records request method, endpoint path, HTTP status code, and Response_Time for every request processed.
2. THE Application SHALL emit application-level error logs to a file on the EC2 instance for every HTTP 5xx response returned.
3. THE Application SHALL run on a single EC2 instance hosting Apache HTTP Server, Laravel, and PostgreSQL, with no load balancers, caches, queues, or additional external services, and SHALL allow standard concurrent request processing by Apache.
