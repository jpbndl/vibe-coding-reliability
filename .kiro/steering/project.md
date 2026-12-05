# Project: Vibe Coding Reliability — MCQ Exam Application

## Purpose

This is a simple web-based multiple-choice examination application built as an experimental case study for the research:  
**"Service Degradation Detection in Vibe Coding Using Synthetic Transactions and Infrastructure Metrics."**

Its role is to serve as a measurable workload target for evaluating application performance, infrastructure resource utilization, and service degradation under varying concurrent load conditions.

## Technology Stack

| Layer | Technology |
|---|---|
| Web Framework | Laravel (PHP) |
| Templating | Laravel Blade |
| Database | PostgreSQL |
| Web Server | Apache HTTP Server |
| OS | Amazon Linux 2023 |
| Compute | Amazon EC2 |

## Functional Scope (Strict)

The application implements **only** these three functions:

1. **Question retrieval** — Fetch and display predefined multiple-choice examination questions.
2. **Answer submission** — Accept and process a user's selected answers.
3. **Score calculation** — Compute and display the examination result.

## Out of Scope (Do Not Implement)

- Authentication or user management
- Administration dashboards
- Examination management (CRUD for questions)
- Timers or time-limited sessions
- Result reporting or analytics
- Any dependency not directly required by the three functions above

## Design Constraints

- Keep the architecture as simple as possible.
- The application must support automated synthetic transactions (scripted HTTP requests simulating exam sessions end-to-end).
- The application must withstand concurrent workload testing without requiring session-aware or authenticated state.
- Minimize moving parts: no queues, caches, background jobs, or external services beyond EC2 + PostgreSQL + Apache.

## Research Context

All implementation and infrastructure decisions should be evaluated against their observability with Amazon CloudWatch — CPU, memory, request latency, error rates, and database query performance are the primary signals of interest.
