# UTM Buddy

A chat helper for UTM students. Ask about buses, offices, courses, lecturers, events and campus life.

- **Team:** Group 6, SCSE3103 Cognitive Computing
- **Shahtaj:** understanding questions and languages
- **Tarin:** answers and storage
- **Tanzid:** buses and walking routes
- **Faysal:** the screen
- **Last updated:** 30 December 2026

## What the app can do

- Chat in English, Malay, Chinese and Indonesian
- Understand short names and typos, like "CP", "KDSE" and "libary"
- Understand chat slang, like "mcm mne nk g n28 dr kdse", "open anot" and "咋办"
- Notice when a student is angry, sad or stressed, and reply kindly
- Notice clear sarcasm, like "wow great, the bus is late again"
- Ask what a new slang word means, and use it after students check it
- Give a 24-hour helpline when someone may be in danger
- Answer campus questions and show the source
- Answer study questions: credits, exams, FYP, internship, dropping a course, visa, hostel
- Say if an office is open now, or when you get there
- Send you to the right office for a problem, like theft, account or fees
- Tell you about Computing lecturers: their research, projects and email
- Show coming UTM and UTMXCITE events, exam dates and holidays
- Check the time and tell you which bus to take
- Tell you when to be at the stop and where to get off
- Join buses and walking in one trip
- Tell you when buses are on a break
- Know there are no buses on public holidays and semester breaks
- Ask students for quicker ways
- Ask other students when it doesn't know, and tell you who to contact for now
- Suggest an answer when 3 students agree, and say it is only a suggestion
- Use a student's shortcut only after it has been checked
- Let staff upload Word or text files, then answer from them

## Try it

1. Install Python 3.
2. Open this folder in the terminal.
3. Run `python3 -B -m src.web`
4. Open http://127.0.0.1:8765

## How the app works, step by step

How to read this:

- ✅ = built
- ⬜ = still to do
- The name in brackets is the person in charge.
- **"First version by Shahtaj"** means Shahtaj made the first version. The person in charge still needs to check it.

### 1. The student asks a question

- ✅ Chat screen in UTM colours (Faysal, first version by Shahtaj)
- ✅ Old chats are kept in the side menu (Faysal, first version by Shahtaj)
- ⬜ Choose: keep this screen or use Streamlit (Faysal)

### 2. The app understands the question

- ✅ Find the language (Shahtaj)
- ✅ Fix typos and short names (Shahtaj)
- ✅ Read Malay short forms, Manglish, Chinese and Indonesian slang (Shahtaj)
- ✅ Notice feelings and swear words (Shahtaj)
- ✅ Notice clear sarcasm (Shahtaj)
- ⬜ Notice hidden sarcasm. It still misses most of it (Shahtaj)
- ✅ Test on real public messages from students and Twitter (Shahtaj)
- ⬜ Check the slang list with Malay and Chinese speakers (Everyone)
- ✅ Sort it: campus fact, place, route, food, or can't help (Shahtaj)
- ✅ Ask back when something is missing, like "Where are you now?" (Shahtaj)
- ⬜ Test with new questions from real students (Everyone)

### 3. The app finds the answer

- ✅ First campus facts, test questions and source list (Tarin)
- ✅ More answers, now 62 with sources (Tarin, first version by Shahtaj)
- ✅ 49 study and student-life answers from UTM's 2026 rules and pages (Tarin, first version by Shahtaj)
- ✅ 26 offices with contacts, and opening hours when UTM shows them (Tarin, first version by Shahtaj)
- ✅ The right office for 28 kinds of problems and needs (Tarin, first version by Shahtaj)
- ✅ 119 Computing staff from UTM's public pages (Tarin, first version by Shahtaj)
- ✅ Events, exam dates and holidays (Tarin, first version by Shahtaj)
- ⬜ Replace the 7 sample answers with real ones (Tarin)
- ⬜ Call the offices that show no opening hours, like UTMi (Tarin)
- ⬜ Add new events every month (Tarin)

### 4. If it is a trip, the app plans the way

- ✅ Bus times from UTM Fleet (Tanzid, first version by Shahtaj)
- ✅ Walking paths from the map (Tanzid, first version by Shahtaj)
- ✅ Join buses and walking by the clock (Tanzid, first version by Shahtaj)
- ✅ Know public holidays and semester breaks (Tanzid, first version by Shahtaj)
- ✅ Say if the office will be open when you arrive (Tanzid, first version by Shahtaj)
- ⬜ Check the bus times against UTM's pictures (Tanzid)
- ⬜ Try 12 real trips on campus (Tanzid)

### 5. The app replies in the student's language

- ✅ Replies in 4 languages (Shahtaj)
- ⬜ Check 40 translated questions (Shahtaj)
- ⬜ Fluent speakers check the translations (Everyone)

### 6. Students teach the app

- ✅ Save questions it can't answer (Tarin, first version by Shahtaj)
- ✅ Student forum: ask, answer, agree or disagree (Faysal and Tarin, first version by Shahtaj)
- ✅ Suggest an answer in the chat when 3 students agree (Tarin, first version by Shahtaj)
- ✅ Keep safety and health questions out of the forum (Tarin, first version by Shahtaj)
- ✅ Ask students for quicker ways (Tanzid and Tarin, first version by Shahtaj)
- ✅ Teach the app new slang words (Shahtaj)
- ✅ Two students check a tip, then a moderator approves it (Tarin, first version by Shahtaj)
- ✅ Approved shortcuts change the routes (Tanzid, first version by Shahtaj)

### 7. Staff add documents

- ✅ Upload Word and text files (Tarin, first version by Shahtaj)
- ✅ Answer from approved files (Shahtaj)
- ⬜ Read PDF files (Tarin)
- ⬜ Agree to keep this feature (Everyone)

### 8. Get ready to go live

- ⬜ Add real logins (Faysal)
- ⬜ Test with 4 to 6 students (Everyone)

### 9. Hand it in

- ✅ Put this version on GitHub (Shahtaj)
- ⬜ Agree to use this version (Everyone)
- ⬜ Update the project document (Everyone)

## What each person still has to do

- **Shahtaj**
  - ⬜ Check 40 translated questions
  - ⬜ Notice more hidden sarcasm
- **Tarin**
  - ⬜ Replace the 7 sample answers
  - ⬜ Add PDF reading
  - ⬜ Check the storage, forum and uploads
  - ⬜ Check the study answers, offices and lecturers
  - ⬜ Call offices with no opening hours
  - ⬜ Add new events every month
- **Tanzid**
  - ⬜ Check the bus times
  - ⬜ Try 12 real trips
  - ⬜ Check the route planner and holidays
- **Faysal**
  - ⬜ Choose this screen or Streamlit
  - ⬜ Add real logins
  - ⬜ Check the chat and forum screens
- **Everyone**
  - ⬜ Collect new questions from real students
    1. Ask your friends if you can use their messages.
    2. Save them as a text file in a folder named `var`. A WhatsApp export works too.
    3. Run `python3 -B tests/check_real_messages.py var/messages.txt`
    4. It hides senders' names and numbers, then shows what the app understood. Check for other names before you share it.
  - ⬜ Check the translations and the slang list
  - ⬜ Agree on this version and the upload feature
  - ⬜ Test with 4 to 6 students
  - ⬜ Update the project document

## Keep this page up to date

1. Finish a task.
2. Change its ⬜ to ✅, in the steps and in your own list.
3. If someone else built it, say so in the brackets.
4. Change the "Last updated" date.
5. Add your proof to [CONTRIBUTIONS.md](CONTRIBUTIONS.md).

## Good to know

- Logins are pretend for now, so run it only on your own computer.
- Times at stops along the way are estimates.
- Sample answers are clearly marked.
- We took help from AI tools to build this. People still need to check the answers and translations.
- Study rules are for bachelor's students. Some details are for Computing only.
- Lecturer details come from UTM's own public pages, not LinkedIn.
- Bus times: UTM Fleet, in force from 12 October 2026.
- Slang was tested on public texts: the NUS SMS Corpus and the Malaysian Dataset. No messages are saved here.
- Walking paths: © OpenStreetMap contributors.

## More details

- [Technical notes](docs/technical-notes.md)
- [Who did what, with proof](CONTRIBUTIONS.md)
