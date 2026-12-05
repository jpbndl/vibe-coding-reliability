<?php

namespace Tests\Feature;

use App\Models\Option;
use App\Models\Question;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class ConcurrentSubmissionTest extends TestCase
{
    use RefreshDatabase;

    /**
     * Seed questions and return metadata for building answers.
     */
    private function seedQuestions(int $count = 3): array
    {
        $results = [];

        for ($q = 1; $q <= $count; $q++) {
            $question = Question::create(['prompt' => "Question {$q}"]);
            $correctOption = null;
            $wrongOption = null;

            for ($i = 0; $i < 4; $i++) {
                $isCorrect = ($i === 0);
                $option = Option::create([
                    'question_id' => $question->id,
                    'text'        => "Option " . ($i + 1) . " for Q{$q}",
                    'is_correct'  => $isCorrect,
                ]);
                if ($isCorrect) {
                    $correctOption = $option;
                } elseif ($wrongOption === null) {
                    $wrongOption = $option;
                }
            }

            $results[] = [
                'question'       => $question,
                'correct_option' => $correctOption,
                'wrong_option'   => $wrongOption,
            ];
        }

        return $results;
    }

    /**
     * Two simulated sessions submit with different answers and get different scores.
     */
    public function test_independent_sessions_produce_independent_scores(): void
    {
        $data = $this->seedQuestions(3);

        // Session A: all correct answers
        $correctAnswers = [];
        foreach ($data as $item) {
            $correctAnswers[$item['question']->id] = $item['correct_option']->id;
        }

        // Session B: all wrong answers
        $wrongAnswers = [];
        foreach ($data as $item) {
            $wrongAnswers[$item['question']->id] = $item['wrong_option']->id;
        }

        $responseA = $this->withSession(['_token' => 'token-a'])
            ->post('/exam/submit', array_merge(['_token' => 'token-a'], ['question' => $correctAnswers]));

        $responseB = $this->withSession(['_token' => 'token-b'])
            ->post('/exam/submit', array_merge(['_token' => 'token-b'], ['question' => $wrongAnswers]));

        $responseA->assertStatus(200);
        $responseA->assertSee('3 out of 3');

        $responseB->assertStatus(200);
        $responseB->assertSee('0 out of 3');
    }

    /**
     * Session A's score is not affected by Session B's answers.
     */
    public function test_submission_scores_are_isolated_per_session(): void
    {
        $data = $this->seedQuestions(2);

        // Session A: answers question 1 correctly only
        $answersA = [
            $data[0]['question']->id => $data[0]['correct_option']->id,
        ];

        // Session B: answers question 2 correctly only
        $answersB = [
            $data[1]['question']->id => $data[1]['correct_option']->id,
        ];

        $responseA = $this->withSession(['_token' => 'token-a'])
            ->post('/exam/submit', array_merge(['_token' => 'token-a'], ['question' => $answersA]));

        $responseB = $this->withSession(['_token' => 'token-b'])
            ->post('/exam/submit', array_merge(['_token' => 'token-b'], ['question' => $answersB]));

        // Session A should score 1 out of 2 — not affected by Session B's answer
        $responseA->assertStatus(200);
        $responseA->assertSee('1 out of 2');

        // Session B should also score 1 out of 2 — not affected by Session A's answer
        $responseB->assertStatus(200);
        $responseB->assertSee('1 out of 2');
    }
}
