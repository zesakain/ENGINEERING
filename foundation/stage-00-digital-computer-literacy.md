# Stage 0: Digital and Computer Literacy

**Prerequisites**: None. Zero prior technical knowledge is assumed.  
**Goal**: Understand what a computer actually is, how files and folders work, how to open and use a terminal safely, how to create and edit a plain-text file with `nano`, and how to protect yourself digitally.  
**Next Stage**: [Stage 1: Computing Foundations](stage-01-computing-foundations.md) · **Reference**: [Progressive Technical Glossary](progressive-glossary.md)

---

## How to Read This Stage

Every major topic in this stage follows the **14-Step Beginner-Friendly Teaching Sequence**. Do not rush past the early steps—they build the mental picture that makes everything else obvious later.

---

## Unit 0.1: What Is a Computer? (Hardware, Software, and IPOS)

### 1. Familiar Problem
Imagine you are baking a cake from a recipe. You need ingredients (flour, eggs), a kitchen with tools (bowl, oven), written instructions (the recipe), a counter to mix things on, and a pantry to store leftover ingredients. If you only have a recipe and no oven, nothing gets baked. If you have an oven and no recipe, you don't know what temperature to set.

### 2. Why It Is Needed
People often treat a computer like a magic black box: you press buttons and things appear on a screen. When something goes wrong—a program freezes, a file disappears, or a computer slows down—you cannot fix it if you do not know which part is the "kitchen" (physical parts) and which part is the "recipe" (instructions).

### 3. Plain Language
A computer is a machine that follows step-by-step instructions to take information in, work on it, show or send out a result, and save things for later.

- The **physical parts you can touch** (screen, keyboard, chips inside the case) are **hardware**.
- The **written instructions** that tell the physical parts what to do (web browser, calculator, operating system) are **software**.

### 4. Technical Term
- **Hardware**: The physical electronic and mechanical components of a computer system.
- **Software**: Computer programs and data—sequences of instructions stored electronically that tell hardware how to operate.
- **IPOS Cycle (Input → Processing → Output → Storage)**: The four fundamental functions every computer performs.

### 5. Relationships
Hardware and software cannot work without each other:
- **Software** gives commands.
- **Hardware** carries out those commands using electricity.
- Together, they run the **IPOS cycle** continuously.

```mermaid
flowchart LR
    I["Input (Keyboard, Mouse, Mic)"] --> P["Processing (CPU)"]
    P --> O["Output (Screen, Speakers, Printer)"]
    P <--> S["Storage (SSD / Hard Drive / USB)"]
```

### 6. Mechanism
1. **Input**: You press a key or click a mouse. Electrical signals travel into the computer.
2. **Processing**: The **CPU** (Central Processing Unit—the computer's main calculator) reads the active software's instructions and processes your input.
3. **Output**: The result is sent to an output device—for example, pixels lighting up on your monitor.
4. **Storage**: If you choose to save your work, it is written to a storage drive (like an SSD or hard drive) so it survives even when the power is turned off.

### 7. Concrete Example
You open a calculator app, type `2 + 2`, and press `Enter`:
- **Input**: Pressing `2`, `+`, `2`, and `Enter` on the keyboard.
- **Processing**: The CPU executes the calculator software's addition instructions.
- **Output**: The monitor displays `4`.
- **Storage**: If you copy `4` into a note and save it, the note is stored on your drive.

### 8. Demonstration
Look at the computer or phone you are using right now and identify all four parts physically:
- **Input**: Keyboard, trackpad/mouse, touchscreen, microphone.
- **Processing**: Inside the laptop/desktop case (you cannot see the CPU directly without opening the case).
- **Output**: Monitor/screen, speakers/headphones.
- **Storage**: The internal SSD/drive (and any USB flash drive plugged in).

### 9. Explain Every Part
- **CPU**: The "brain" that only does simple math and logic, very fast (billions of times per second).
- **Memory (RAM)** vs. **Storage (SSD/HDD)**: Think of **RAM** as your kitchen counter (fast, temporary workspace—cleared when you turn off the computer) and **Storage** as your pantry (keeps things even when the power is off). We will study this deeply in [Stage 1](stage-01-computing-foundations.md).

### 10. Experiment
Unplug your mouse (or turn off your trackpad temporarily) and notice that the computer still runs, but **Input** is limited to the keyboard. Plug it back in. Now turn off your monitor (or dim the screen brightness to zero)—the computer is still **Processing**, even though **Output** is invisible.

### 11. Common Mistakes
- **Mistake**: Calling the monitor "the computer."  
  **Correction**: On a desktop, the monitor is just an **Output** screen. The actual computer is the tower/box containing the CPU, RAM, and storage.
- **Mistake**: Confusing "the internet" with "the computer."  
  **Correction**: Your computer can run software and open saved files with no internet connection at all.

### 12. Verification
Ask yourself: *If I unplug the power cord before saving a document, why is the document lost?*  
Because it was only in temporary workspace (RAM) and had not been written to permanent **Storage**.

### 13. Complex Application
Every large server in a data center—running websites, email, or cloud storage—still follows the exact same IPOS cycle. Its "Input" comes from network cables instead of a keyboard, and its "Output" goes back out over network cables.

### 14. Mastery Check
1. Give two examples of hardware and two examples of software.
2. Trace what happens in the IPOS cycle when you type a message and send it.
3. Why does software need hardware, and why does hardware need software?

---

## Unit 0.2: Applications vs. Operating System, Files, and Directories

### 1. Familiar Problem
Suppose you have a physical office desk with thousands of loose papers scattered everywhere. To stay organized, you put related papers into **folders** (like "Receipts" and "Taxes") and place those folders inside a **filing cabinet**. Also, if five different people want to use the same printer and desk at the same time, you need an **office manager** to coordinate who gets the printer first so papers don't get mixed up.

### 2. Why It Is Needed
A computer stores hundreds of thousands of pieces of data (photos, documents, programs). Without a folder system, finding anything would be impossible. And without an "office manager," two apps trying to use the screen or speaker at the same time would crash into each other.

### 3. Plain Language
- A **file** is a single named container of information (a photo, a text note, a song, or a program).
- A **directory** (commonly called a **folder**) is a container that holds files and other folders.
- An **Operating System (OS)** is the master software ("office manager") that controls all hardware and lets other programs run safely. Examples: **Linux** (Ubuntu, Debian, Fedora), **Windows**, **macOS**.
- An **Application** (app) is a specialized program you use to do a specific task (a web browser, a text editor, a music player). Applications run *on top of* the Operating System.

### 4. Technical Term
- **File**: A named collection of bytes stored on a filesystem.
- **Directory (Folder)**: A special filesystem entry that maps human-readable names to files and subdirectories, forming a **hierarchical tree**.
- **Operating System (OS)**: System software that manages hardware resources, enforces permissions, and provides common services for applications.
- **File Extension**: The suffix after the last dot in a filename (e.g., `.txt` in `notes.txt`), which hints to humans and programs what kind of data is inside.

### 5. Relationships
```
+---------------------------------------------------+
|   Applications (Browser, Text Editor, Terminal)   |
+---------------------------------------------------+
|   Operating System (Linux / Windows / macOS)      |
+---------------------------------------------------+
|   Hardware (CPU, RAM, SSD, Keyboard, Network)     |
+---------------------------------------------------+
```

### 6. Mechanism
When you double-click a file or ask an application to open `notes.txt`, the application does **not** directly spin the disk or read raw electricity from the SSD. Instead, the application asks the **Operating System**: *"Please find the file named `notes.txt` inside the `Documents` directory and hand me its contents."* The OS checks if the file exists, checks if you are allowed to read it, fetches the data from storage, and gives it to the application.

### 7. Concrete Example
Look at how folders nest inside each other like an upside-down tree:

```text
/ (the root of the entire computer)
└── home/
    └── student/          <-- This is your "Home directory" (~)
        ├── Desktop/
        ├── Documents/
        │   └── notes.txt
        └── Downloads/
```

### 8. Demonstration
Notice the symbols in that tree:
- `/` (forward slash): At the very start, `/` means the **root**—the top-level folder that contains everything on a Linux system. Between names (like `home/student/Documents`), `/` acts as a **separator** showing one folder is inside another.
- `~` (tilde—the wavy line usually found next to the `1` key on your keyboard): In Linux, `~` is a shorthand nickname for **your personal home directory** (for example, `/home/student`).

### 9. Explain Every Part
- **Why `/` instead of `\`?** Windows uses a backslash (`\`) for folders (`C:\Users\student`), while Linux and macOS use a forward slash (`/`). In this academy, we use `/` because we are learning Linux and internet standards.
- **What is `.txt`?** In `notes.txt`, `notes` is the name, `.` (dot) separates the name from the extension, and `txt` means **plain text** (just letters, numbers, and punctuation—no bold fonts, no hidden formatting).
- **What is Plain Text vs. Rich Text?** A Microsoft Word file (`.docx`) is *rich text* (full of hidden styling codes). A `.txt` file is *plain text*—every character in it is readable directly. Systems engineers configure almost everything using **plain text** files.

### 10. Experiment
On your current computer (Windows, macOS, or Linux), open your graphical file manager (File Explorer / Finder / Files):
1. Create a new folder named `sea-practice` inside your `Documents` folder.
2. Look at the path bar at the top of the window to see the chain of folders leading to `sea-practice`.

### 11. Common Mistakes
- **Mistake**: Thinking a folder "contains" data the same way a file does.  
  **Correction**: A folder is just an organizer/list pointing to files and other folders.
- **Mistake**: Putting spaces in filenames when working with technical tools (e.g., `my notes.txt`).  
  **Correction**: In engineering, prefer hyphens or underscores (`my-notes.txt` or `my_notes.txt`). Spaces require extra quoting in the terminal.

### 12. Verification
Check your `Documents` folder: you should see `sea-practice` listed inside it, and clicking into it should show an empty folder.

### 13. Complex Application
Later, when you configure a Linux web server or firewall, you will edit plain-text files inside system directories like `/etc/nginx/` or `/etc/nftables.conf`. Understanding the `/` root and folder tree now means you will never feel lost inside `/etc/`.

### 14. Mastery Check
1. What is the difference between an Operating System and an Application?
2. In Linux, what does `/` mean at the very beginning of a path, and what does `~` mean?
3. Why do systems engineers use plain-text files instead of Word documents for configuration?

---

## Unit 0.3: Keyboard, Desktop, Opening a Terminal, and Editing Text with `nano`

### 1. Familiar Problem
Clicking icons with a mouse works well when you want to do **one** thing once. But imagine you need to create 500 folders, check why a server stopped working, or configure a machine that doesn't even have a screen attached. Clicking buttons with a mouse becomes slow, exhausting, or impossible.

### 2. Why It Is Needed
To control a computer with precision and speed—and to manage Linux servers remotely—you need to talk to the computer using **typed text** in a **terminal**, and you need a **terminal text editor** (`nano`) to write and edit files without needing a mouse.

### 3. Plain Language
- A **Terminal** is a window where you type text commands to the computer, and the computer types text answers back to you.
- **`nano`** is a simple, beginner-friendly text editor that runs *inside* the terminal window. It lets you write and save plain-text files using keyboard shortcuts.

### 4. Technical Term
- **Terminal Emulator**: A graphical application that opens a window providing a text-based interface to the shell.
- **Prompt**: The text printed by the shell waiting for your command (for example: `student@laptop:~$ `).
- **Modifier Key (`Ctrl`)**: A key held down while pressing another key to trigger a shortcut rather than typing a letter. Written as `Ctrl+O` or `^O`.

### 5. Relationships
- Your **Desktop Environment** (the graphical screen with icons and windows) launches the **Terminal** application.
- Inside the Terminal, you run commands or launch **`nano`** to edit **plain-text files** stored in **directories**.

### 6. Mechanism
When you press a key inside a terminal, the terminal sends that character to a program called the **shell** (which we will study deeply in [Stage 2](stage-02-os-and-linux-entry.md)). When you press `Enter` (also labeled `Return` on some keyboards), you are telling the computer: *"I am finished typing this line—execute it now."*

### 7. Concrete Example
Here is what a typical Linux terminal prompt looks like:

```text
student@ubuntu:~$ 
```

Do not be intimidated by those symbols! Every single character has a simple meaning:
- `student` — Your **username** (who is logged in).
- `@` — Pronounced "at". Separates your username from the computer's name.
- `ubuntu` — The **hostname** (the name of this computer).
- `:` — A colon separator.
- `~` — Your **current directory** (`~` means your personal home folder).
- `$` — Means you are a **normal user** (not the all-powerful administrator, which shows `#`).
- The blinking rectangle/line after `$ ` is the **cursor**, waiting for you to type.

### 8. Demonstration: Your First Terminal & `nano` Session

> [!NOTE]
> **How to open a terminal**:
> - **Ubuntu / Debian Desktop**: Press `Ctrl+Alt+T`, or open the Applications menu and search for **Terminal**.
> - **macOS**: Press `Cmd+Space`, type `Terminal`, and press `Enter`.
> - **Windows**: We recommend installing Ubuntu in a virtual machine or WSL2 as shown in [Lab Environment Setup](../laboratories/environment/lab-environment-setup.md) or [Progressive Labs](progressive-labs-levels-1-to-10.md).

Let's type your very first commands and create a text file with `nano`:

```bash
pwd
nano hello.txt
```

Inside `nano`, type:
```text
Hello, Systems Engineering Academy!
This is my first plain-text file.
```

Now save and exit `nano`:
1. Press **`Ctrl+O`** (hold down the `Ctrl` key, tap `O`, then release both). Notice at the bottom of `nano` it asks: `File Name to Write: hello.txt`.
2. Press **`Enter`** to confirm the filename `hello.txt`.
3. Press **`Ctrl+X`** to exit `nano` and return to your terminal prompt.

Now display the file you just created:
```bash
cat hello.txt
```

### 9. Explain Every Part
Let's dissect every single piece you just used:
- `pwd`: Stands for **Print Working Directory**. It asks the computer: *"Which folder am I standing in right now?"* Pressing `Enter` runs it.
- `nano hello.txt`: Launches the `nano` editor and tells it to open (or create, if it doesn't exist yet) a file named `hello.txt` in your current folder.
- `^O` / `^X` at the bottom of `nano`: The caret symbol **`^`** means the **`Ctrl`** key! So `^O Write Out` means "Press `Ctrl+O` to save (write out to disk)." `^X Exit` means "Press `Ctrl+X` to close `nano`."
- `Enter`: Confirms your choice or submits a command.
- `cat hello.txt`: `cat` (short for *concatenate*) reads the file `hello.txt` and prints its contents onto the terminal screen.

### 10. Experiment
1. Open `hello.txt` again using `nano hello.txt`.
2. Use the **arrow keys** (not the mouse!) to move the cursor to the end of the second line.
3. Press `Enter` to make a new line, and type your name.
4. Save with `Ctrl+O`, press `Enter`, and exit with `Ctrl+X`.
5. Run `cat hello.txt` to see your updated text.

### 11. Common Mistakes
- **Mistake**: Trying to click with the mouse inside `nano` to move the cursor.  
  **Correction**: By default, `nano` uses the **keyboard arrow keys** (`↑`, `↓`, `←`, `→`) to move the cursor.
- **Mistake**: Typing `Ctrl+S` in an old terminal expecting it to save, and the terminal appears frozen!  
  **Correction**: In `nano`, save is **`Ctrl+O`**, not `Ctrl+S`. (If your terminal ever freezes from `Ctrl+S`, press `Ctrl+Q` to unfreeze it.)
- **Mistake**: Pressing `Ctrl+O` and forgetting to press `Enter` afterward.  
  **Correction**: `Ctrl+O` asks you to confirm the filename. You must press `Enter` to actually write the file.

### 12. Verification
Run:
```bash
ls
cat hello.txt
```
- `ls` (list) should show `hello.txt` in the output.
- `cat hello.txt` should print all three lines you typed, including your name.

### 13. Complex Application
Later in this academy, you will use `nano` (or `vim`) to edit real Linux configuration files—such as network settings, DNS zones, and firewall rules—on servers that have no graphical desktop at all.

### 14. Mastery Check
1. In the prompt `alice@server:~$`, what do `alice`, `server`, `~`, and `$` each mean?
2. What does `^` mean in `nano`'s bottom help bar (e.g., `^X Exit`)?
3. Write down the exact key sequence to save a file and exit `nano`.

---

## Unit 0.4: Basic Digital Safety

### 1. Familiar Problem
In the physical world, you lock your front door, you don't hand your house keys to strangers, and you don't drink from an unlabeled bottle you found on the sidewalk. On a computer, beginners often do the digital equivalent—using `123456` as a password, clicking unknown links, or pasting mysterious commands from random websites.

### 2. Why It Is Needed
A single careless click or weak password can compromise your files, steal your accounts, or destroy your operating system. Systems engineers must build safe habits from Day 1.

### 3. Plain Language
Digital safety means protecting your accounts, your files, and your computer by:
1. Using strong, unique passwords (or a password manager).
2. Keeping software updated so known security holes are fixed.
3. Keeping backups of important files.
4. Never running commands or programs you do not understand from untrusted sources.

### 4. Technical Term
- **Authentication**: Proving who you are (e.g., with a password or cryptographic key).
- **Patch / Update**: A software release that fixes bugs and security vulnerabilities.
- **Backup**: An independent copy of your data stored separately so you can recover if the original is deleted or damaged.
- **Phishing**: A social-engineering trick where an attacker impersonates a trusted person or website to steal your credentials.

### 5. Relationships
Security is not a single tool—it is a set of habits connecting **Identity** (passwords), **Software** (updates), **Data** (backups), and **Behavior** (verifying before executing).

### 6. Mechanism
Attackers rarely "hack through walls" like in movies. Most compromises happen because:
- Someone reused a weak password.
- Someone ran outdated software with a publicly known flaw.
- Someone tricked a user into running malicious code or typing their password on a fake page.

### 7. Concrete Example
- **Weak password**: `password123` (guessed in milliseconds by automated tools).
- **Strong passphrase**: `correct-horse-battery-staple-94!` (long, random, unique to one account).

### 8. Demonstration
Before you ever copy-paste a command from the internet into your terminal, stop and read it:
- Does it start with `sudo` (administrator power)?
- Does it delete files (`rm`)?
- Does it download and immediately run a script (`curl ... | bash`)?
If you cannot explain what every part of the command does, **do not run it**.

### 9. Explain Every Part
- **Why backups matter**: Hardware fails. SSDs die. Humans make typos. A backup means a mistake is an inconvenience, not a disaster.
- **Why updates matter**: Software is written by humans and contains bugs. Security updates close doors that attackers already know how to open.

### 10. Experiment
Check your current password habits: Do you reuse the same password across multiple websites? If so, plan to use a reputable password manager (such as Bitwarden or KeePassXC) so every account has a unique password.

### 11. Common Mistakes
- **Mistake**: Saving important files only on a single USB stick or only in one folder with no backup.  
  **Correction**: Follow the **3-2-1 rule** for important data: 3 copies, on 2 different media, with 1 copy off-site.
- **Mistake**: Typing your password when a random popup or email link asks you to "verify your account urgently."  
  **Correction**: Navigate to the official website yourself instead of clicking urgent email links.

### 12. Verification
You have a plain-text file `hello.txt` created safely in your home directory (`~`), and you know not to run unknown commands without dissecting them first.

### 13. Complex Application
In [Domain J: Security Engineering](../subjects/security/j1-security-architecture-hardening.md), these basic safety habits scale up into enterprise hardening, least privilege, SSH key authentication, and automated backups.

### 14. Mastery Check
1. Why should you never copy-paste a command into your terminal if you don't understand what it does?
2. What is the difference between a weak password and a strong passphrase?
3. Why is a backup still necessary even if you have a brand-new computer?

---

## Stage 0 Completion Checklist

Before moving to **[Stage 1: Computing Foundations](stage-01-computing-foundations.md)**, verify that you have met all [Mastery-Based Progression Rules](index.md#3-mastery-based-progression-rules-8-criteria):

- [ ] I can explain Hardware vs. Software and the IPOS cycle in plain language.
- [ ] I can explain the difference between an Operating System and an Application.
- [ ] I know what `/` and `~` mean in Linux paths.
- [ ] I have opened a terminal, created `hello.txt` with `nano`, saved it (`Ctrl+O`, `Enter`), exited (`Ctrl+X`), and verified it with `cat hello.txt`.
- [ ] I completed **Level 1** in [Progressive Labs (Levels 1–10)](progressive-labs-levels-1-to-10.md).

**Next**: [Stage 1: Computing Foundations →](stage-01-computing-foundations.md)
