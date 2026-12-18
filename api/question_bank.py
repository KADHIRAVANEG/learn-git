"""Validated Git criteria compiled from data, with literal shell arguments."""
import shlex
from pathlib import PurePosixPath
from typing import Literal
from pydantic import BaseModel, Field, model_validator


def quote(value):
    return shlex.quote(value)


class Criterion(BaseModel):
    kind: Literal['file', 'content', 'branch', 'tag', 'commits', 'subject']
    ref: str = Field(default='main', pattern=r'^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$')
    path: str = Field(default='answer.txt', max_length=150)
    value: str = Field(default='', max_length=500)
    count: int = Field(default=1, ge=1, le=100)

    @model_validator(mode='after')
    def safe_path(self):
        p = PurePosixPath(self.path)
        if not self.path or p.is_absolute() or '..' in p.parts or '.git' in p.parts:
            raise ValueError('Use a relative repository file path')
        return self

    def compile(self):
        ref = quote('refs/heads/' + self.ref)
        obj = quote('refs/heads/' + self.ref + ':' + self.path)
        if self.kind == 'file':
            return f'git cat-file -e {obj}'
        if self.kind == 'content':
            return f'git show {obj} | grep -Fxq -- {quote(self.value)}'
        if self.kind == 'branch':
            return f'git show-ref --verify --quiet {ref}'
        if self.kind == 'tag':
            return f'test "$(git cat-file -t {quote("refs/tags/" + self.ref)})" = tag'
        if self.kind == 'commits':
            return f'test "$(git rev-list --count {ref})" -ge {self.count}'
        return f'git log --format=%s {ref} | grep -Fxq -- {quote(self.value)}'


class QuestionSpec(BaseModel):
    title: str = Field(min_length=1, max_length=100, pattern=r'\S')
    text: str = Field(min_length=1, max_length=2000, pattern=r'\S')
    hint: str = Field(default='', max_length=1000)
    difficulty: Literal['beginner', 'intermediate', 'advanced'] = 'beginner'
    criteria: list[Criterion] = Field(min_length=2, max_length=2)
    files: dict[str, str] = Field(default_factory=dict, max_length=20)

    @model_validator(mode='after')
    def files_valid(self):
        for path in self.files:
            Criterion(kind='file', path=path)
        paths = sorted(self.files)
        if any(b.startswith(a + '/') for a in paths for b in paths if a != b):
            raise ValueError('A template file cannot also be a directory')
        if sum(len(v.encode()) for v in self.files.values()) > 64000:
            raise ValueError('Template exceeds 64 KB')
        return self

    def bank_entry(self):
        return self.text, self.hint, *[c.compile() for c in self.criteria]
