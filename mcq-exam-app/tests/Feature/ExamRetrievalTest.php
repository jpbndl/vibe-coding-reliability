<?php

namespace Tests\Feature;

use App\Models\Option;
use App\Models\Question;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

class ExamRetrievalTest extends TestCase
{
    use RefreshDatabase;

    /**
     * Helper: create a question with 4 options (1 correct).
     */
    private function createQuestion(string $prompt, int $correctIndex = 0): Question
    {
        $question = Question::create(['prompt' => $prompt]);

        for ($i = 0; $i < 4; $i++) {
            Option::create([
                'question_id' => $question->id,
                'text'        => "Option " . ($i + 1) . " for: {$prompt}",
                'is_correct'  => ($i === $correctIndex),
            ]);
        }

        return $question;
    }

    public function test_exam_page_returns_200(): void
    {
        $this->createQuestion('What is 1 + 1?');

        $response = $this->get('/exam');

        $response->assertStatus(200);
    }

    public function test_exam_page_displays_all_questions(): void
    {
        $this->createQuestion('Question Alpha');
        $this->createQuestion('Question Beta');
        $this->createQuestion('Question Gamma');

        $response = $this->get('/exam');

        $response->assertStatus(200);
        $response->assertSee('Question Alpha');
        $response->assertSee('Question Beta');
        $response->assertSee('Question Gamma');
    }

    public function test_exam_page_contains_csrf_token(): void
    {
        $this->createQuestion('Any question?');

        $response = $this->get('/exam');

        $response->assertStatus(200);
        $response->assertSee('_token', false);
    }

    public function test_exam_page_shows_message_when_no_questions(): void
    {
        // No questions seeded

        $response = $this->get('/exam');

        $response->assertStatus(200);
        $response->assertSee('No questions are available');
    }

    public function test_questions_displayed_in_consistent_order(): void
    {
        $q1 = $this->createQuestion('First Question');
        $q2 = $this->createQuestion('Second Question');
        $q3 = $this->createQuestion('Third Question');

        $response = $this->get('/exam');

        $response->assertStatus(200);

        $body = $response->getContent();
        $pos1 = strpos($body, 'First Question');
        $pos2 = strpos($body, 'Second Question');
        $pos3 = strpos($body, 'Third Question');

        $this->assertLessThan($pos2, $pos1, 'First question should appear before second');
        $this->assertLessThan($pos3, $pos2, 'Second question should appear before third');
    }
}
