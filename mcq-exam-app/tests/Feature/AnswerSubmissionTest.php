<?php

namespace Tests\Feature;

use App\Models\Option;
use App\Models\Question;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class AnswerSubmissionTest extends TestCase
{
    use RefreshDatabase;

    /**
     * Helper: seed N questions with 4 options each (1 correct).
     * Returns array of ['question' => Question, 'correct_option' => Option].
     */
    private function seedQuestions(int $count = 3): array
    {
        $results = [];

        for ($q = 1; $q <= $count; $q++) {
            $question = Question::create(['prompt' => "Question {$q}"]);
            $correctOption = null;

            for ($i = 0; $i < 4; $i++) {
                $isCorrect = ($i === 0); // first option is always correct
                $option = Option::create([
                    'question_id' => $question->id,
                    'text'        => "Option " . ($i + 1) . " for Q{$q}",
                    'is_correct'  => $isCorrect,
                ]);
                if ($isCorrect) {
                    $correctOption = $option;
                }
            }

            $results[] = ['question' => $question, 'correct_option' => $correctOption];
        }

        return $results;
    }

    public function test_submit_all_correct_answers_returns_full_score(): void
    {
        $data = $this->seedQuestions(3);

        $answers = [];
        foreach ($data as $item) {
            $answers[$item['question']->id] = $item['correct_option']->id;
        }

        $response = $this->withSession(['_token' => 'test-token'])
            ->post('/exam/submit', array_merge(['_token' => 'test-token'], ['question' => $answers]));

        $response->assertStatus(200);
        $response->assertSee('3 out of 3');
    }

    public function test_submit_all_wrong_answers_returns_zero_score(): void
    {
        $data = $this->seedQuestions(3);

        $answers = [];
        foreach ($data as $item) {
            // Pick a wrong option (index 1 — not the correct one at index 0)
            $wrongOption = $item['question']->options->where('is_correct', false)->first();
            $answers[$item['question']->id] = $wrongOption->id;
        }

        $response = $this->withSession(['_token' => 'test-token'])
            ->post('/exam/submit', array_merge(['_token' => 'test-token'], ['question' => $answers]));

        $response->assertStatus(200);
        $response->assertSee('0 out of 3');
    }

    public function test_submit_missing_answers_treated_as_incorrect(): void
    {
        $data = $this->seedQuestions(3);

        // Only answer the first question correctly, leave the rest unanswered
        $answers = [
            $data[0]['question']->id => $data[0]['correct_option']->id,
        ];

        $response = $this->withSession(['_token' => 'test-token'])
            ->post('/exam/submit', array_merge(['_token' => 'test-token'], ['question' => $answers]));

        $response->assertStatus(200);
        $response->assertSee('1 out of 3');
    }

    public function test_submit_invalid_option_ids_treated_as_incorrect(): void
    {
        $data = $this->seedQuestions(2);

        // Submit bogus option IDs that don't exist
        $answers = [
            $data[0]['question']->id => 99999,
            $data[1]['question']->id => 88888,
        ];

        $response = $this->withSession(['_token' => 'test-token'])
            ->post('/exam/submit', array_merge(['_token' => 'test-token'], ['question' => $answers]));

        $response->assertStatus(200);
        $response->assertSee('0 out of 2');
    }

    public function test_submit_with_valid_csrf_token_succeeds(): void
    {
        $data = $this->seedQuestions(1);

        // Get the exam page to obtain CSRF token
        $getResponse = $this->get('/exam');
        $getResponse->assertStatus(200);

        // Extract CSRF token from response
        preg_match('/<input[^>]+name="_token"[^>]+value="([^"]+)"/', $getResponse->getContent(), $matches);
        $csrfToken = $matches[1] ?? null;

        $this->assertNotNull($csrfToken, 'CSRF token should be present in GET /exam response');

        // Submit with valid CSRF token and correct answer
        $answers = [
            $data[0]['question']->id => $data[0]['correct_option']->id,
        ];

        $response = $this->withSession(['_token' => $csrfToken])
            ->post('/exam/submit', array_merge(['_token' => $csrfToken], ['question' => $answers]));

        // Should succeed and show score
        $response->assertStatus(200);
        $response->assertSee('1 out of 1');
    }
}
