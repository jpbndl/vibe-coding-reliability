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
