/**
 * k6 workload script: MCQ examination workflow.
 *
 * Each iteration is one examination transaction by a new examinee:
 *   1. GET  /exam         -> 200, 10 questions x 4 options, session cookie, CSRF token
 *   2. think time         (simulated answering, excluded from transaction duration)
 *   3. POST /exam/submit  -> 200, predefined answers, score must be exactly "10 out of 10"
 *
 * Configuration (environment variables, pass with -e NAME=value):
 *   TARGET_URL   Base URL of the application      required, e.g. http://YOUR_EC2_PUBLIC_IP
 *   VUS          Number of virtual users          default 1
 *   DURATION     Test duration (k6 format)        default 1m
 *   THINK_TIME   Seconds between GET and POST     default 1   (0 disables)
 *   TEST_ID      Label added to every sample      default adhoc
 *
 * ANSWER_KEY mirrors database/seeders/ExamSeeder.php and the CloudWatch canary:
 * zero-based position of the correct option for each question, in display order.
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { parseHTML } from 'k6/html';
import { Counter, Rate, Trend } from 'k6/metrics';

const BASE_URL = (__ENV.TARGET_URL || 'http://YOUR_EC2_PUBLIC_IP').replace(/\/$/, '');
const VUS = parseInt(__ENV.VUS || '1', 10);
const DURATION = __ENV.DURATION || '1m';
const THINK_TIME = parseFloat(__ENV.THINK_TIME || '1');
const TEST_ID = __ENV.TEST_ID || 'adhoc';

const ANSWER_KEY = [1, 0, 2, 1, 2, 2, 2, 3, 1, 2];
const EXPECTED_QUESTIONS = ANSWER_KEY.length;
const OPTIONS_PER_QUESTION = 4;
const EXPECTED_SCORE = `${EXPECTED_QUESTIONS} out of ${EXPECTED_QUESTIONS}`;

// Custom research metrics
const transactionDuration = new Trend('transaction_duration', true); // ms, GET + POST, no think time
const transactionSuccess = new Rate('transaction_success');          // full workflow passed
const transactionsCompleted = new Counter('transactions_completed'); // successful transactions
const transactionsFailed = new Counter('transactions_failed');
const http5xxRate = new Rate('http_5xx_rate');                       // comparable to CloudWatch error rate

export const options = {
    scenarios: {
        exam_workload: {
            executor: 'constant-vus',
            vus: VUS,
            duration: DURATION,
            gracefulStop: '30s',
        },
    },
    tags: { test_id: TEST_ID },
    summaryTrendStats: ['avg', 'min', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
    // No thresholds yet: performance limits will be set after preliminary testing.
};

function record5xx(res) {
    http5xxRate.add(res.status >= 500);
}

function fail(reason) {
    transactionSuccess.add(false);
    transactionsFailed.add(1, { reason });
}

export default function () {
    // New examinee each iteration: drop cookies kept by this VU from the last iteration.
    http.cookieJar().clear(BASE_URL);

    // Step 1: question retrieval
    const getStart = Date.now();
    const page = http.get(`${BASE_URL}/exam`, { tags: { name: 'GET /exam' } });
    const getMs = Date.now() - getStart;
    record5xx(page);

    const pageOk = check(page, {
        'GET /exam status 200': (r) => r.status === 200,
    });
    if (!pageOk) {
        return fail(`get_status_${page.status}`);
    }

    const doc = parseHTML(page.body);
    const token = doc.find('input[name="_token"]').attr('value');

    // Group radio option ids by question, in document order
    const questions = new Map();
    const radios = doc.find('input[type="radio"]');
    for (let i = 0; i < radios.size(); i++) {
        const name = radios.eq(i).attr('name');
        const value = radios.eq(i).attr('value');
        if (!questions.has(name)) { questions.set(name, []); }
        questions.get(name).push(value);
    }

    const cookies = http.cookieJar().cookiesForURL(BASE_URL);
    const hasSession = Object.keys(cookies).some((k) => k.includes('session'));
    const allHaveFour = [...questions.values()].every((o) => o.length === OPTIONS_PER_QUESTION);

    const structureOk = check(null, {
        'session cookie set': () => hasSession,
        'CSRF token present': () => typeof token === 'string' && token.length > 0,
        [`${EXPECTED_QUESTIONS} questions`]: () => questions.size === EXPECTED_QUESTIONS,
        [`${OPTIONS_PER_QUESTION} options per question`]: () => allHaveFour,
    });
    if (!structureOk) {
        return fail('page_structure');
    }

    // Step 2: simulated answering time (not part of transaction duration)
    if (THINK_TIME > 0) {
        sleep(THINK_TIME);
    }

    // Step 3: answer submission with session cookie (automatic) and CSRF token
    const form = { _token: token };
    [...questions.entries()].forEach(([name, optionIds], i) => {
        form[name] = optionIds[ANSWER_KEY[i]];
    });

    const postStart = Date.now();
    const result = http.post(`${BASE_URL}/exam/submit`, form, {
        tags: { name: 'POST /exam/submit' },
        redirects: 0,
    });
    const postMs = Date.now() - postStart;
    record5xx(result);

    const scoreMatch = result.body ? result.body.match(/class="score">\s*(\d+ out of \d+)\s*</) : null;
    const score = scoreMatch ? scoreMatch[1] : null;

    const submitOk = check(result, {
        'POST /exam/submit status 200': (r) => r.status === 200,
        [`score is exactly "${EXPECTED_SCORE}"`]: () => score === EXPECTED_SCORE,
    });
    if (!submitOk) {
        return fail(result.status === 200 ? 'score_mismatch' : `post_status_${result.status}`);
    }

    transactionDuration.add(getMs + postMs);
    transactionSuccess.add(true);
    transactionsCompleted.add(1);
}
