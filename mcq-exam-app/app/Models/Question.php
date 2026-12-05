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
