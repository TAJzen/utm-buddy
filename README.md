# UTM Buddy

A chat helper for UTM students. Ask about buses, places, food and campus services.

- **Team:** Group 6, SCSE3103 Cognitive Computing
- **Shahtaj:** understanding questions and languages
- **Tarin:** answers and storage
- **Tanzid:** buses and walking routes
- **Faysal:** the screen
- **Last updated:** 28 December 2026

## What the app can do

- Chat in English, Malay, Chinese and Indonesian
- Understand short names and typos, like "CP", "KDSE" and "libary"
- Answer campus questions and show the source
- Check the time and tell you which bus to take
- Tell you when to be at the stop and where to get off
- Join buses and walking in one trip
- Tell you when buses are on a break
- Ask students for quicker ways
- Use a student's tip only after it has been checked
- Let staff upload Word or text files, then answer from them
- Save questions it can't answer, so someone can answer them later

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
- **"First version by Shahtaj"** means Shahtaj built it with AI help. The person in charge still needs to check it.

### 1. The student asks a question

- ✅ Chat screen in UTM colours (Faysal, first version by Shahtaj)
- ✅ Old chats are kept in the side menu (Faysal, first version by Shahtaj)
- ⬜ Choose: keep this screen or use Streamlit (Faysal)

### 2. The app understands the question

- ✅ Find the language (Shahtaj)
- ✅ Fix typos and short names (Shahtaj)
- ✅ Sort it: campus fact, place, route, food, or can't help (Shahtaj)
- ✅ Ask back when something is missing, like "Where are you now?" (Shahtaj)
- ⬜ Test with new questions from real students (Everyone)

### 3. The app finds the answer

- ✅ First campus facts, test questions and source list (Tarin)
- ✅ More answers, now 62 with sources (Tarin, first version by Shahtaj)
- ⬜ Replace the 7 sample answers with real ones (Tarin)

### 4. If it is a trip, the app plans the way

- ✅ Bus times from UTM Fleet (Tanzid, first version by Shahtaj)
- ✅ Walking paths from the map (Tanzid, first version by Shahtaj)
- ✅ Join buses and walking by the clock (Tanzid, first version by Shahtaj)
- ⬜ Check the bus times against UTM's pictures (Tanzid)
- ⬜ Try 12 real trips on campus (Tanzid)
- ⬜ Add public holidays and semester breaks (Tanzid)

### 5. The app replies in the student's language

- ✅ Replies in 4 languages (Shahtaj)
- ⬜ Check 40 translated questions (Shahtaj)
- ⬜ Fluent speakers check the translations (Everyone)

### 6. Students teach the app

- ✅ Save questions it can't answer (Tarin, first version by Shahtaj)
- ✅ Ask students for quicker ways (Tanzid and Tarin, first version by Shahtaj)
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
- ⬜ Update the AI-use section (Everyone)

## What each person still has to do

- **Shahtaj**
  - ⬜ Check 40 translated questions
- **Tarin**
  - ⬜ Replace the 7 sample answers
  - ⬜ Add PDF reading
  - ⬜ Check the storage, tips and uploads
- **Tanzid**
  - ⬜ Check the bus times
  - ⬜ Try 12 real trips
  - ⬜ Add holidays and semester breaks
  - ⬜ Check the route planner
- **Faysal**
  - ⬜ Choose this screen or Streamlit
  - ⬜ Add real logins
  - ⬜ Check the chat screen
- **Everyone**
  - ⬜ Collect new questions from real students
  - ⬜ Check the translations
  - ⬜ Agree on this version and the upload feature
  - ⬜ Test with 4 to 6 students
  - ⬜ Update the project document and AI-use section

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
- AI helped write the code, answers and translations. People still need to check them.
- Bus times: UTM Fleet, in force from 12 October 2026.
- Walking paths: © OpenStreetMap contributors.

## More details

- [Technical notes](docs/technical-notes.md)
- [Who did what, with proof](CONTRIBUTIONS.md)
