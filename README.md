# bayview-ai-voice-service-desk
# Voice AI Service Desk Agent for a Community College (ElevenAgents demo)

2-minute demo: <link>

## The problem
College service desks spend most calls on a few repeat questions, and after-hours callers get nothing.
I ran a 16-person service desk handling 20,000+ tickets a year, so I designed this from the operator's side.

## What it does
- Answers common IT questions from the college's own policy documents
- Checks ticket status (ticket number + last name must both match)
- Opens tickets and escalates to a person by clear rules
- Refuses to share student information (FERPA guardrails)

## How it works
Caller -> ElevenAgents voice agent -> knowledge base (4 policy docs) + webhook tools -> Python ticket API

## Design choices
- Lookups use POST so personal details never appear in URLs or logs
- A wrong last name gets the same answer as a missing ticket
- The agent never handles passwords or MFA codes

## What testing changed
<your change log from the 14 test calls>

## What production would need
<the table below, in your words>

## Run it yourself
<the commands from Step 5>
