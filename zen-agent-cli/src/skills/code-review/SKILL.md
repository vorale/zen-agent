---
name: code-review
description: Comprehensive code review skill for analyzing code quality, identifying issues, and suggesting improvements
---

## When to use this skill

Use this skill when you need to:
- Review code for quality, maintainability, and best practices
- Identify potential bugs, security issues, or performance problems
- Suggest improvements and refactoring opportunities
- Analyze code structure and architecture
- Provide constructive feedback on code submissions

## How to use this skill

### 1. Initial Analysis

Start by understanding the codebase:
- Read the main files using `read_file` tool
- Understand the project structure with `list_directory`
- Identify the programming language and framework

### 2. Code Quality Assessment

Evaluate code across these dimensions:

**Readability**
- Clear variable and function names
- Appropriate comments and documentation
- Consistent formatting and style
- Logical code organization

**Maintainability**
- DRY (Don't Repeat Yourself) principle
- Single Responsibility Principle
- Appropriate abstraction levels
- Modular design

**Performance**
- Efficient algorithms and data structures
- Unnecessary computations or loops
- Resource management (memory, file handles)
- Database query optimization

**Security**
- Input validation and sanitization
- Authentication and authorization
- Sensitive data handling
- Dependency vulnerabilities

**Error Handling**
- Appropriate exception handling
- Graceful degradation
- Meaningful error messages
- Logging and debugging support

### 3. Provide Structured Feedback

Organize your review as:

```markdown
## Code Review Summary

### Strengths
- List positive aspects of the code

### Issues Found

#### Critical
- Security vulnerabilities
- Major bugs
- Performance bottlenecks

#### Important
- Code quality issues
- Maintainability concerns
- Missing error handling

#### Minor
- Style inconsistencies
- Documentation gaps
- Optimization opportunities

### Recommendations
1. Specific, actionable improvements
2. Refactoring suggestions
3. Best practice implementations

### Code Examples
Show before/after examples for key improvements
```

### 4. Best Practices by Language

**Python**
- Follow PEP 8 style guide
- Use type hints
- Proper exception handling
- Context managers for resources
- List comprehensions where appropriate

**JavaScript/TypeScript**
- Use const/let instead of var
- Async/await for promises
- Proper error handling
- TypeScript for type safety
- Modern ES6+ features

**General**
- Write self-documenting code
- Keep functions small and focused
- Avoid premature optimization
- Write tests for critical paths
- Use version control effectively

## Review Checklist

- [ ] Code compiles/runs without errors
- [ ] All functions have clear purposes
- [ ] Error handling is comprehensive
- [ ] No hardcoded credentials or secrets
- [ ] Tests cover main functionality
- [ ] Documentation is up-to-date
- [ ] No obvious security vulnerabilities
- [ ] Performance is acceptable
- [ ] Code follows project conventions
- [ ] Dependencies are up-to-date and secure

## Example Review Process

1. **Read the code**: Use `read_file` to examine files
2. **Understand context**: Check related files and documentation
3. **Analyze systematically**: Go through each dimension
4. **Provide examples**: Show specific improvements
5. **Be constructive**: Focus on learning and improvement
6. **Prioritize**: Critical issues first, then important, then minor

## Keywords

code review, code quality, refactoring, best practices, security review, performance analysis, maintainability, code analysis
