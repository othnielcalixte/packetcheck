"""Builds the guide page from the tested lesson files, so the code on the page is exactly what was run."""
import html
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
LESSON1 = HERE / "lesson1"
LESSON2 = HERE / "lesson2"
code = (LESSON1 / "packetcheck" / "reader.py").read_text(encoding="utf-8")
table = (LESSON1 / "out_table.txt").read_text(encoding="utf-8").rstrip()
code2 = (LESSON2 / "packetcheck" / "verify.py").read_text(encoding="utf-8")
test2 = (LESSON2 / "tests" / "test_verify.py").read_text(encoding="utf-8")
demo2 = (LESSON2 / "out_demo.txt").read_text(encoding="utf-8").rstrip()
assert (LESSON2 / "packetcheck" / "reader.py").read_text(encoding="utf-8") == code, "lesson2 must use Lesson 1's reader.py"
LESSON3 = HERE / "lesson3"
code3 = (LESSON3 / "packetcheck" / "settings.py").read_text(encoding="utf-8")
test3 = (LESSON3 / "tests" / "test_settings.py").read_text(encoding="utf-8")
demo3 = (LESSON3 / "out_demo.txt").read_text(encoding="utf-8").rstrip()
env_example = (LESSON3 / ".env.example").read_text(encoding="utf-8").rstrip()
gitignore = (LESSON3 / ".gitignore").read_text(encoding="utf-8").rstrip()
for earlier in [("packetcheck", "reader.py"), ("packetcheck", "verify.py"), ("tests", "test_verify.py")]:
    assert (LESSON3.joinpath(*earlier)).read_text(encoding="utf-8") == (LESSON2.joinpath(*earlier)).read_text(encoding="utf-8"), earlier
LESSON4 = HERE / "lesson4"
code4 = (LESSON4 / "packetcheck" / "schemas.py").read_text(encoding="utf-8")
test4 = (LESSON4 / "tests" / "test_schemas.py").read_text(encoding="utf-8")
demo4 = (LESSON4 / "out_demo.txt").read_text(encoding="utf-8").rstrip()
schema4 = (LESSON4 / "out_schema_fact.txt").read_text(encoding="utf-8").rstrip()
for earlier in [("packetcheck", "reader.py"), ("packetcheck", "verify.py"), ("packetcheck", "settings.py"),
                ("tests", "test_verify.py"), ("tests", "test_settings.py"), (".env.example",), (".gitignore",)]:
    assert (LESSON4.joinpath(*earlier)).read_text(encoding="utf-8") == (LESSON3.joinpath(*earlier)).read_text(encoding="utf-8"), earlier
LESSON5 = HERE / "lesson5"
code5 = (LESSON5 / "packetcheck" / "llm.py").read_text(encoding="utf-8")
code5f = (LESSON5 / "packetcheck" / "fake.py").read_text(encoding="utf-8")
test5 = (LESSON5 / "tests" / "test_llm.py").read_text(encoding="utf-8")
ping5 = (LESSON5 / "out_ping.txt").read_text(encoding="utf-8").rstrip()
card5 = (LESSON5 / "out_card.txt").read_text(encoding="utf-8").rstrip()
for earlier in [("packetcheck", "reader.py"), ("packetcheck", "verify.py"), ("packetcheck", "settings.py"),
                ("packetcheck", "schemas.py"), ("tests", "test_verify.py"), ("tests", "test_settings.py"),
                ("tests", "test_schemas.py"), (".env.example",), (".gitignore",)]:
    assert (LESSON5.joinpath(*earlier)).read_text(encoding="utf-8") == (LESSON4.joinpath(*earlier)).read_text(encoding="utf-8"), earlier
e = html.escape

# ---- split a lesson file at its PART banners ---------------------------------------------
banner = re.compile(r"^# =+\n# PART (\d) - (.+)\n# =+\n", re.M)


def split_parts(source):
    marks = list(banner.finditer(source))
    found = []
    for i, m in enumerate(marks):
        start = 0 if i == 0 else m.start()          # part 1 also carries the file's docstring
        end = marks[i + 1].start() if i + 1 < len(marks) else len(source)
        found.append((m[1], m[2], source[start:end].rstrip() + "\n"))
    return found


parts = split_parts(code)
parts2 = split_parts(code2)
parts3 = split_parts(code3)
parts4 = split_parts(code4)
parts5 = split_parts(code5)
parts5f = split_parts(code5f)

EXPLAIN = {
    "1": """<p>Every Python file starts by bringing in the tools it needs. The first group comes with Python
(the <em>standard library</em>). The second group is what you installed with pip.</p>
<ul>
<li><b><code>Path</code></b> is how modern Python talks about files and folders. It works the same on
your Mac and your Windows work laptop, which is why the whole project uses it.</li>
<li><b><code>SUPPORTED</code></b> is a <em>set</em> (curly braces, no duplicates). Checking
<code>".pdf" in SUPPORTED</code> is instant, even with many items.</li>
<li>A name in CAPITALS means "a setting that never changes". Python doesn't enforce it; it's a habit
every Python programmer reads the same way.</li>
</ul>""",
    "2": """<p>A <b>dataclass</b> is a class whose only job is to hold data. You list the fields with their
types and Python writes the setup code for you. Then <code>Unit(label="page 1", text="...")</code>
just works.</p>
<ul>
<li><b><code>Unit</code></b> = one labeled piece: page 2 of a PDF, one Excel sheet, one Word section.</li>
<li><b><code>DocText</code></b> = one whole file: its name, fingerprint, which library read it, its units
and any warnings.</li>
<li><b><code>field(default_factory=list)</code></b>: if you wrote <code>units: list = []</code>, every
<code>DocText</code> would share <em>one</em> list. Add a unit to one file and it shows up in all
of them. <code>default_factory</code> builds a fresh list for each object. This catches almost
every Python learner once.</li>
<li>The two methods are ordinary functions that belong to the class. <code>self</code> means "this
particular file". <code>as_prompt_text()</code> builds the exact text the AI will read in Lesson 6.</li>
</ul>""",
    "3": """<p>Three small helpers, each doing one thing.</p>
<ul>
<li><b><code>fingerprint()</code></b> reads the file's raw bytes (<code>"rb"</code>) 1&nbsp;MB at a time
and feeds them to SHA-256. Same bytes always give the same 64-character fingerprint, so two copies
of a document with different names are caught as duplicates. Later the fingerprint tells
PacketCheck which files are new, so it only pays the AI to read those.</li>
<li><b><code>with open(...) as f:</code></b> opens the file and closes it automatically when the
block ends, even if something goes wrong.</li>
<li><b><code>clean_cell()</code></b> tidies one table cell: empty stays empty, a float like
<code>3.2700000000000001</code> becomes <code>3.27</code> (<code>:.6g</code> = up to 6
significant digits), and messy spacing becomes single spaces.</li>
<li><b><code>save_section()</code></b> adds a Word section only if it actually has text.</li>
</ul>""",
    "4": """<p><code>find_files()</code> walks the whole folder and sorts every file into one of three
lists. This is the "inventory" step a careful reviewer does first.</p>
<ul>
<li><b><code>folder.rglob("*")</code></b> means everything, in every subfolder.</li>
<li><b><code>continue</code></b> means "skip the rest of the loop for this file and go to the next".
Each check below throws out one kind of file: folders, hidden files, Office lock files
(<code>~$report.docx</code>), then types we can't read.</li>
<li><b><code>seen</code></b> is a dictionary from fingerprint to the first file name with it. If a
fingerprint is already in <code>seen</code>, the file is a duplicate.</li>
<li>The function returns <em>three</em> values at once. The caller unpacks them:
<code>to_read, skipped, duplicates = find_files(folder)</code>.</li>
</ul>""",
    "5": """<p>One reader per file type, and every reader gives back the same two things:
<code>(units, warnings)</code>. Because they all match, the rest of the program doesn't care which
reader ran.</p>
<ul>
<li><b>PDF:</b> <code>enumerate(pdf.pages, start=1)</code> gives you the page number and the page
together. A page with almost no text is probably a scanned image, so it gets a warning instead of
being silently empty.</li>
<li><b>Word:</b> <code>iter_inner_content()</code> walks paragraphs <em>and</em> tables in reading
order. A heading starts a new unit, so findings can say <code>section: Summary of change</code>.
Merged table cells repeat their text, so a cell equal to the one before it is dropped.</li>
<li><b>Excel:</b> <code>data_only=True</code> gives the <em>result</em> of a formula (the Cpk value),
not the formula text. Every row keeps its real row number, <code>R6:</code>, so a finding can point
at "sheet Control Plan, R6". Empty cells at the end of a row are dropped.
<code>getattr(sheet, "sheet_state", "visible")</code> means "use this attribute if it exists,
otherwise assume visible".</li>
<li><b><code>READERS</code></b> is a dictionary whose values are <em>functions</em>. Look up
<code>".pdf"</code> and you get <code>read_pdf</code>, ready to call. A new file type = one new reader
plus one new line here.</li>
</ul>""",
    "6": """<p>This is where it all comes together.</p>
<ul>
<li><b><code>try</code> / <code>except</code></b>: try to read the file; if <em>anything</em> goes
wrong, catch the error and return a <code>DocText</code> marked <code>"failed"</code> with the reason.
In a 300-file packet, one corrupt PDF must never stop the whole review. It gets reported, and the
other 299 files are still read.</li>
<li><b><code>read_packet()</code></b> is the one function the rest of PacketCheck will call:
find the files, read each one, hand back the results.</li>
</ul>""",
    "7": """<p>This block lets you run the file from the terminal to see what it does.</p>
<ul>
<li><b><code>if __name__ == "__main__":</code></b> is true only when you run this file directly. When a
later lesson does <code>from packetcheck.reader import read_packet</code>, this block is skipped.</li>
<li><b><code>sys.argv</code></b> is the list of words you typed: <code>sys.argv[1]</code> is the folder,
<code>sys.argv[2]</code> (optional) is part of a file name to print in full.</li>
<li><b><code>f"{doc.file_name[:48]:48}"</code></b> cuts the name to 48 characters, then pads it to 48,
so the columns line up. <code>:&gt;5</code> right-aligns a number in 5 spaces.</li>
</ul>""",
}


def codeblock(text, lang="python", cid=""):
    ident = f' id="{cid}"' if cid else ""
    return (f'<div class="code"><button class="copy" type="button">Copy</button>'
            f'<pre><code class="language-{lang}"{ident}>{e(text)}</code></pre></div>')


EXPLAIN2 = {
    "1": """<p>Two new standard-library tools, one import from your own code, and a "swap table".</p>
<ul>
<li><b><code>from .reader import Unit, read_packet</code></b>: the dot means "from <em>this</em>
package", so it's your Lesson 1 file. That's also why you always run with
<code>python -m packetcheck.verify</code>: <code>-m</code> runs the file <em>as part of the package</em>,
so the dot works.</li>
<li><b><code>str.maketrans({...})</code></b> builds a swap table from a dictionary: each key character
becomes its value. Later, <code>text.translate(CHARACTER_FIXES)</code> does every swap in one go.
<code>"\\u2013"</code> is the en dash written by its Unicode number, so you can type it on any
keyboard. The comment shows what it looks like.</li>
<li><b><code>re</code></b> (regular expressions) finds text by <em>pattern</em> rather than by exact
spelling. You only need four symbols here: <code>\\b</code> start of a word, <code>\\d+</code> one or
more digits, <code>\\s*</code> any amount of space, <code>$</code> end of the text. So
<code>\\br\\d+:\\s*</code> means "r, some digits, a colon, maybe spaces": the <code>r6: </code> row
numbers your reader added.</li>
<li><b><code>r"..."</code></b> is a <em>raw string</em>: Python leaves the backslashes alone so
<code>re</code> sees them. Always write patterns as raw strings.</li>
<li><b><code>re.compile(...)</code></b> turns the pattern into an object once, so it's reused for every
quote instead of being rebuilt each time.</li>
</ul>""",
    "2": """<p><code>norm()</code> is the heart of the file. A quote and a document can say the same thing
and still be different strings: <code>"REV D"</code> vs <code>"Rev D"</code>, a long dash vs a short
one, <code>"Part Number | 7741-0251"</code> vs <code>"Part Number 7741-0251"</code>. Before comparing,
both sides go through the same clean-up, so only real differences are left.</p>
<ul>
<li>Each line takes <code>text</code>, changes one thing and stores it back in <code>text</code>.
Read it top to bottom like a checklist.</li>
<li><b><code>text or ""</code></b>: if <code>text</code> is <code>None</code> or empty, use
<code>""</code>. A safe start that means no line below can crash.</li>
<li><b><code>" ".join(text.split())</code></b>: <code>split()</code> with nothing in the brackets
splits on <em>any</em> run of spaces, tabs or new lines and drops the empty bits, then
<code>join</code> glues the words back with single spaces. It's the most useful one-liner in Python
text work.</li>
<li><b><code>.strip(" .,:;\\"'")</code></b> removes any of <em>those characters</em> from both ends
(not that exact string). So <code>"part number."</code> and <code>"part number"</code> match.</li>
<li>The golden rule: always compare <code>norm(quote)</code> with <code>norm(text)</code>. Normalize
only one side and nothing will match.</li>
</ul>""",
    "3": """<p>Three helpers for working with the labels from Lesson 1.</p>
<ul>
<li><b><code>label_key()</code></b> makes a label searchable: normalized, with
<code>(hidden)</code> and any <code>rows 1-200</code> ending removed. (Your Lesson 1 reader never
adds <code>rows ...</code>, but the real project splits giant sheets that way, so the check is
ready for it.)</li>
<li><b><code>label_name()</code></b> keeps only the name: <code>sheet PFMEA Rev D</code> →
<code>pfmea rev d</code>. <b>Slicing</b> <code>name[5:]</code> means "from character 5 to the end";
writing <code>name[len("sheet"):]</code> says <em>why</em> it's 5.</li>
<li><b><code>mentions()</code></b> solves a real bug: <code>"page 1" in "page 12"</code> is
<code>True</code>. The fix is to find the key, then look at the character right after it. If it's a
digit, that wasn't a match, so keep searching further along.
<code>while True:</code> loops until a <code>return</code> ends it. <code>.find()</code> gives the
position, or <code>-1</code> when there's nothing (left) to find.</li>
</ul>""",
    "4": """<p>When the AI says "page 2", which units is it talking about? It writes locations in its own
words: <code>"Page 2 of the report"</code>, <code>"sheet Control Plan, R6"</code>. So instead of
expecting an exact match, we ask the reverse question: <em>which labels appear inside the location it
wrote?</em></p>
<ul>
<li>The pattern <b>empty list, loop, <code>append</code>, return</b> is how you build a list
step by step. You'll use it in every lesson.</li>
<li>The <b>second chance</b>: if nothing matched, look for Word headings written without the
<code>section:</code> in front. Only Word labels contain a <code>:</code>, so
<code>":" in unit.label</code> limits it to them.</li>
</ul>""",
    "5": """<p>For quotes that aren't found word for word, we measure how close they come:
the share of the quote's words that appear in a unit.</p>
<ul>
<li>Count, then divide: <code>found / len(words)</code>. In Python 3, <code>/</code> always gives a
decimal (<code>9 / 10</code> is <code>0.9</code>); <code>//</code> would round down to a whole number.</li>
<li><b>Guard against dividing by zero</b>: a quote with no real words returns <code>0.0</code> before
the division can crash.</li>
<li>Know the weakness: <code>word in text</code> means "appears <em>anywhere</em> inside", so
<code>"7741-0215"</code> counts as found inside <code>"cp-7741-0215"</code>. That's why
"approximate" always means <em>a human should look</em>. Experiment 1 below shows it happening.</li>
</ul>""",
    "6": """<p>The one function every later lesson calls. It runs the checks from strictest to loosest, and
the first one that succeeds <b>returns</b> straight away.</p>
<ul>
<li><b><code>-&gt; tuple[str, str]</code></b> says it returns two strings, which the caller unpacks:
<code>status, found_in = check_quote(...)</code>.</li>
<li><b>Order matters.</b> If a quote is on page 2 <em>and</em> page 5 and the AI said page 5, step 1
answers <code>verified, page 5</code>. Run step 3 first and you'd wrongly say "relocated to page 2".</li>
<li><b>Relocated isn't a failure.</b> The quote is real; the AI just got the place wrong. The code
returns the right label so the finding can be corrected, not thrown away.</li>
<li><b>"Best so far"</b> (step 4) is a classic loop: start with nothing, and keep a unit only when it
beats the best one seen. <code>None</code> means "no unit yet".</li>
</ul>""",
    "7": """<p>A small demo, so you can watch every outcome happen on the real sample files.</p>
<ul>
<li><b><code>EXAMPLES</code></b> is a list of tuples. <code>for name_part, quote, location in checks:</code>
unpacks each tuple into three names in one go.</li>
<li><b><code>len(sys.argv) not in (2, 5)</code></b>: either just the folder (run the examples) or folder +
file + quote + location (check yours). Anything else prints the usage line.</li>
<li><b><code>{quote!r}</code></b> prints the value with quotes around it, so you can see stray spaces.
<b><code>{found_in or '-'}</code></b> prints a dash when the label is empty.
<b><code>{status.upper():12}</code></b> shouts the status and pads it to 12 characters.</li>
</ul>""",
}


EXPLAIN3 = {
    "1": """<p>A program runs with a set of <b>environment variables</b>: named pieces of text the operating
system hands it, like <code>PATH</code> or <code>HOME</code>. Python shows them as a dictionary,
<b><code>os.environ</code></b>. PacketCheck's settings are just more of them.</p>
<ul>
<li><b><code>load_dotenv</code></b> (from the <code>python-dotenv</code> package) reads your <code>.env</code>
file and copies each <code>NAME=value</code> line into <code>os.environ</code>. That's all it does. The
package is <i>installed</i> as <code>python-dotenv</code> but <i>imported</i> as <code>dotenv</code>, like
<code>python-docx</code> and <code>docx</code>.</li>
<li><b><code>KNOWN_PROVIDERS</code></b> is a set again, like <code>SUPPORTED</code> in Lesson 1. It's used
to catch typos like <code>PROVIDER=cluade</code> before anything else runs.</li>
</ul>""",
    "2": """<p>Everything in <code>os.environ</code> is <b>text</b>. <code>MAX_TOKENS=8192</code> arrives as
the string <code>"8192"</code>, not the number. Each helper reads one name and turns it into the type the
program needs.</p>
<ul>
<li><b><code>os.environ.get(name, default)</code></b>: a dictionary's <code>.get</code> returns the default
instead of crashing when the key is missing.</li>
<li><b><code>int(text)</code></b> and <b><code>float(text)</code></b> convert text to numbers. They raise
<code>ValueError</code> for text like <code>"8k"</code>, and the message is confusing
(<code>invalid literal for int() with base 10</code>), so we catch it and <b><code>raise</code></b> our own
error that names the setting. <code>from None</code> hides the confusing original.</li>
<li><b><code>None</code> is not <code>0</code>.</b> <code>TEMPERATURE=0</code> means "send zero";
an empty <code>TEMPERATURE=</code> means "send nothing at all". This is the exact bug from your first day:
Claude 5 refuses <em>any</em> temperature, so the real fix was making empty mean <code>None</code>, not
<code>0</code>. The return type <code>float | None</code> says "a float, or None".</li>
<li><b><code>text not in ("off", "0", "no", "false")</code></b>: <code>in</code> works on a tuple too.
Anything else (<code>on</code>, <code>yes</code>, a typo) means on.</li>
</ul>""",
    "3": """<p>The class that holds it all. The rest of PacketCheck only ever does
<code>settings = Settings.load()</code> and then reads <code>settings.model</code>,
<code>settings.api_key</code> and so on.</p>
<ul>
<li><b>Fields with a default go last.</b> Python requires it: once a field has <code>= "open"</code>,
every field after it needs one too.</li>
<li><b><code>@classmethod</code></b> makes a function that belongs to the <em>class</em>. You call it on the
class, <code>Settings.load()</code>, before any object exists, and it builds one. Python passes the class in
as <code>cls</code>, so <code>cls(...)</code> means <code>Settings(...)</code>. It's the usual way to write
"another way to create an object".</li>
<li><b>A real environment variable beats <code>.env</code>.</b> <code>load_dotenv</code> never overwrites a
name that's already set. That lets you try a setting for one run (Experiment 2) and lets the tests set their
own values, without touching the file.</li>
<li><b>Fail fast.</b> An unknown provider is refused here, the moment the program starts, rather than ten
minutes into a 300-file review.</li>
<li><b><code>masked()</code></b>: <code>vars(self)</code> gives the object's fields as a dictionary.
<code>key[:4]</code> is the first 4 characters and <code>key[-2:]</code> the last 2, since a
<b>negative index</b> counts from the end. That's enough to tell <em>which</em> key is loaded and far too
little to use it. Anything that prints settings must print <code>masked()</code>, never the object.</li>
</ul>""",
    "4": """<p>A check you'll use whenever something "can't find the key": what does PacketCheck actually see?</p>
<ul>
<li>The <b><code>try</code> / <code>except ValueError</code></b> around <code>Settings.load()</code> turns your
own clear error messages into one tidy line instead of a page of traceback.</li>
<li><b><code>sys.exit(1)</code></b> stops the program and tells the terminal it failed (0 means success).</li>
<li><b><code>{name:16}</code></b> pads each name to 16 characters, so the values line up in a column.</li>
<li>The notes at the end catch the two most common set-up mistakes: no key at all, or the example text
still in place.</li>
</ul>""",
}


EXPLAIN4 = {
    "1": """<p>One new import, <b>Pydantic</b>, and two lists of allowed words.</p>
<ul>
<li><b><code>BaseModel</code></b> is what every shape in this file is built on. <b><code>Field</code></b> adds
details to one field (a description, a default). <b><code>ValidationError</code></b> is the error Pydantic
raises when data doesn't fit the shape.</li>
<li><b><code>DOC_TYPES</code></b> and <b><code>FACT_KINDS</code></b> are plain lists of words. They aren't
enforced by Python; they're pasted into the descriptions so the AI picks from them. A list (square
brackets) rather than a set keeps them in a fixed order, so the AI sees the same text every time.</li>
<li>This file imports your Lesson 1 and 2 code too, but only the demo at the end uses it.</li>
</ul>""",
    "2": """<p>A Pydantic model is written like a dataclass: a class with typed fields. The difference is that it
<b>checks</b>. Hand it a dictionary with a field missing, or a number where text should be, and it refuses
with a <code>ValidationError</code> that names every problem.</p>
<ul>
<li><b><code>class Fact(BaseModel):</code></b> means "a Fact is a kind of BaseModel", so it gets all of
Pydantic's checking for free. That's <b>inheritance</b>; Part 4 uses it again.</li>
<li><b><code>Field(description=...)</code></b> does nothing for Python. It's written <em>for the AI</em>. When
PacketCheck asks for a <code>Fact</code>, the whole shape is sent with every description, and the
descriptions are how the AI knows that <code>quote</code> must be copied character for character. Writing a
good description is writing part of the prompt.</li>
<li><b>Why comments and not docstrings</b> above each class? Pydantic sends a class's docstring to the AI as
well. The notes in this file are for you, so they're <code>#</code> comments.</li>
<li><b>Every field is <code>str</code>.</b> Even a value like <code>1.20 ±0.05</code> stays as written. The
cross-check (Lesson 8) parses numbers itself, in code it controls. (To type <code>±</code>: Option+Shift+=
on a Mac, Alt+0177 on Windows.)</li>
</ul>""",
    "3": """<p>The card is the whole answer for one document: what kind of document, its title and number, a
summary, and lists of facts and concerns.</p>
<ul>
<li><b>Required vs optional.</b> A field with no default (<code>title</code>, <code>summary</code>) must be
in the answer. A field with <code>default=""</code> can be left out and becomes <code>""</code>, which in
PacketCheck always means <em>unknown</em>.</li>
<li><b>Why not <code>None</code> for "unknown"?</b> That's the project's <b>flat</b> rule. A field that can
be "text or nothing" turns into a more complicated shape (<code>anyOf: string, null</code>) that some AI
providers handle badly. An empty string keeps every field one simple type. Experiment 1 shows the
difference.</li>
<li><b><code>list[Fact]</code></b> puts a model inside a model. Pydantic checks every fact in the list too,
so one bad fact names itself: <code>facts.0.quote: Field required</code>.</li>
<li><b><code>default_factory=list</code></b> is the same idea as in Lesson 1: each card gets its own new
list.</li>
</ul>""",
    "4": """<p>What the AI fills in isn't the whole story. After Lesson 2 checks each quote, the code adds the
result, and before saving it adds where the card came from.</p>
<ul>
<li><b><code>class CheckedFact(Fact):</code></b> <em>inherits</em> from <code>Fact</code>: it has all five of
Fact's fields plus <code>check</code> and <code>found_in</code>. Inheritance means you don't repeat the
five fields.</li>
<li><b>The AI never sees these</b>. It's asked for a <code>FactCard</code>, so it can't fill in
<code>check</code> itself and claim its own quotes are verified. The checking is done by your code,
which is the project's rule.</li>
<li><b><code>StoredCard</code></b> is what Lesson 6 saves to disk, one per document. <code>sha256</code> is
the Lesson 1 fingerprint: if the file hasn't changed, the saved card is reused and the AI isn't paid to read
it again. <code>model</code> and <code>prompt_version</code> do the same job when you change the model or
the instructions.</li>
<li><b><code>self.facts + self.concerns</code></b>: <code>+</code> on two lists makes one longer list, so
one loop counts both. <code>counts.get(name, 0) + 1</code> is the counting pattern from the Lesson 2
challenge.</li>
</ul>""",
    "5": """<p>The demo plays the AI: <code>EXAMPLE_ANSWER</code> is exactly the kind of dictionary an AI sends
back, typed by hand, with one quote made up. Then it walks the four steps Lesson 6 will do for real.</p>
<ul>
<li><b><code>FactCard.model_validate(answer)</code></b> turns a dictionary into a checked
<code>FactCard</code>, or raises <code>ValidationError</code>. <code>error.errors()</code> is a list with
one entry per problem; <code>show_problems</code> prints each as <code>facts.0.quote: Field required</code>.</li>
<li><b><code>fact.model_dump()</code></b> goes the other way, model to dictionary.
<b><code>CheckedFact(**dictionary)</code></b>: the two stars unpack the dictionary into
<code>name=value</code> arguments, so a Fact becomes a CheckedFact in one line.</li>
<li><b><code>checked.check, checked.found_in = check_quote(...)</code></b> unpacks the two answers from
Lesson 2 straight into the two new fields.</li>
<li><b><code>model_dump_json()</code></b> / <b><code>model_validate_json()</code></b> turn the card into JSON
text and back, which is how cards are saved to disk. <code>loaded == stored</code> proves nothing was lost.</li>
</ul>""",
}


EXPLAIN5 = {
    "1": """<p>LangChain arrives. Two imports from it are all this file needs to talk to any AI.</p>
<ul>
<li><b><code>SystemMessage</code></b> carries the <em>instructions</em> ("you are a reviewer, copy quotes
exactly"). <b><code>HumanMessage</code></b> carries the <em>request</em> (the document text). Every chat AI
takes a list of messages like this, and LangChain makes the list look the same for every provider.</li>
<li><b><code>class ModelError(RuntimeError):</code></b> makes your own kind of error. It's the smallest
class you can write: it inherits everything from <code>RuntimeError</code> and adds only a name. Then the
rest of the program can catch <em>exactly</em> "the AI call failed" with
<code>except ModelError</code>.</li>
<li><b><code>METHODS</code></b> lists the three ways in the order they're tried.</li>
</ul>""",
    "2": """<p>Three helpers for the messy edges of talking to an AI.</p>
<ul>
<li><b><code>extract_json()</code></b>: ask for JSON and you often get
<code>Here you go: ```json {...} ```</code>. Taking everything from the first <code>{</code> to the last
<code>}</code> cuts the object out. <code>rfind</code> searches from the right.</li>
<li><b><code>content_to_text()</code></b>: a reply's text is usually a string, but some providers send a list
of pieces. This always hands back plain text.</li>
<li><b><code>is_fatal()</code></b>: some errors mean "trying another way is pointless": a wrong key (401), no
permission (403), too many requests (429), no connection. Stopping at once saves two wasted, possibly paid,
calls.</li>
</ul>""",
    "3": """<p>One function, one branch per provider. It's the only code that knows the providers differ.</p>
<ul>
<li><b>Imports inside a branch.</b> <code>from langchain_anthropic import ChatAnthropic</code> runs only when
the provider is <code>claude</code>. That's why your home Mac needs <code>langchain-anthropic</code> but not
<code>langchain-openai</code>, and the work laptop the opposite.</li>
<li><b><code>dict(model=..., api_key=...)</code></b> builds a dictionary with <code>name=value</code> syntax.
<b><code>ChatAnthropic(**options)</code></b> unpacks it back into arguments (Lesson 4's <code>**</code>), which
lets you add <code>base_url</code> only <em>if</em> there is one.</li>
<li><b><code>**extra</code></b> adds the temperature only when <code>.env</code> has one. The empty-means-None
idea from Lesson 3 pays off here: no temperature is sent to Claude 5.</li>
<li><b>The key check comes first.</b> An empty key fails here with
<code>API_KEY is empty in .env</code>, before anything is sent.</li>
</ul>""",
    "4": """<p>The two ways of getting a shaped answer.</p>
<ul>
<li><b><code>chat.with_structured_output(schema, method=...)</code></b> is LangChain's structured output. It
sends your Pydantic shape to the provider and returns a <em>new</em> chat object whose answers come back
as that shape. <code>"json_schema"</code> uses the provider's own feature; <code>"function_calling"</code>
dresses the shape up as a tool the AI must call. Either way you get a <code>FactCard</code>, not text.</li>
<li><b><code>ask_with_prompt()</code></b> is for providers that support neither. It pastes the JSON Schema
(the one you printed in Lesson 4) into the request, checks the reply with Pydantic, and if it's wrong, asks
<em>once more</em> with Pydantic's own error message attached, so the AI knows exactly what to fix.</li>
<li><b><code>send_text</code> is a function passed in as a value.</b> The client hands over its own
<code>text</code> method. Same idea as Lesson 1's dictionary of reader functions.</li>
<li><b><code>except (ValidationError, ValueError)</code></b> catches either kind of error with one
<code>except</code>.</li>
</ul>""",
    "5": """<p>The class every later lesson uses. It holds the settings, builds the chat model once, counts calls,
and picks the way.</p>
<ul>
<li><b>Built on first use.</b> <code>self.chat = None</code> at the start, and <code>chat_model()</code> builds
it the first time. Making a <code>ModelClient</code> costs nothing; only a real call does.</li>
<li><b><code>wait_for_rate_limit()</code></b> counts every call (Lesson 6 reports the count) and, if
<code>MAX_RPM</code> is set, sleeps just long enough to stay under it. <code>time.monotonic()</code> is a clock
that never jumps when the computer changes time zone.</li>
<li><b>The loop over ways</b> is the heart of it: <code>try</code> a way; on error note why and either
<b><code>break</code></b> (fatal, stop now) or <b><code>continue</code></b> (try the next). The first success
is remembered in <code>self.method</code>, so the next 299 documents skip the ways that failed.</li>
<li>If every way fails, <b>one</b> <code>ModelError</code> lists what happened with each, which is exactly
what you need when a new company gateway doesn't work.</li>
</ul>""",
    "6": """<p>Two checks: is the connection working, and can the AI fill your shape from a real document?</p>
<ul>
<li><b><code>class Ping(BaseModel)</code></b> is the smallest possible shape. <code>number: int</code> proves
the answer arrives as a real number: <code>ping.number + 1</code> is <code>43</code>. If it were the text
<code>"42"</code>, adding 1 would be an error.</li>
<li><b><code>except Exception</code> around everything</b>: at the very top of a terminal program, catching
<em>every</em> error to print one clear line (like a wrong key) is fine. Deeper inside the code, catch only
the errors you expect, as Parts 4 and 5 do.</li>
<li><b><code>TEST_INSTRUCTIONS</code></b> is a deliberately short instruction for this test. The real one, with
rules on quoting and severity, lives in <code>prompts.py</code> in Lesson 6.</li>
<li>The user message is laid out the way Lesson 6 will lay it out (<code>File name:</code>, then the text
between <code>--- DOCUMENT TEXT ---</code> markers), which is also what the fake AI reads back.</li>
<li>The imports in the middle of the block (<code>from .reader import read_packet</code>) only run for the
second command, so the connection check stays quick.</li>
</ul>""",
}

EXPLAIN5F = {
    "1": """<p>The fake AI gets the same request a real one would, and has to find its way around it, using
plain string methods from Lesson 2.</p>
<ul>
<li><b><code>find_file_name()</code></b> looks for the line that starts with <code>File name:</code>.</li>
<li><b><code>find_units()</code></b> rebuilds the units from the <code>[label]</code> lines your reader wrote:
a label line starts a new unit, and every other line belongs to the unit before it.
<code>units[-1][1].append(line)</code> reads "the lines list (<code>[1]</code>) of the last unit
(<code>[-1]</code>)".</li>
<li><b><code>tuple[str, list[str]]</code></b> in the return type means each unit is a pair: a label and its
lines.</li>
</ul>""",
    "2": """<p>A class with the same two methods <code>ModelClient</code> calls on a real chat model:
<code>structured()</code> and <code>invoke()</code>. Code that only <em>uses</em> those methods can't tell the
difference. That's the whole trick.</p>
<ul>
<li>It copies the first 3 useful lines of each unit as facts (these will verify), then adds a made-up quote
and a real quote with the wrong page, so the Lesson 2 check visibly works.</li>
<li><b>Never change a list while looping over it.</b> The "wrong page" fact is found in one loop, then added
after the loop ends. Adding to <code>facts</code> inside <code>for fact in facts</code> can make a loop skip
items or run forever.</li>
<li><b><code>FakeReply</code></b> imitates LangChain's reply object: all the client reads from it is
<code>.content</code>.</li>
</ul>""",
}


def render_parts(lesson_parts, explain, prefix):
    out = []
    for num, title, text in lesson_parts:
        out.append(f"""
<section class="part" id="{prefix}-part-{num}">
  <div class="part-head"><span class="pnum">Part {num}</span><h3>{e(title)}</h3></div>
  <div class="explain">{explain[num]}</div>
  {codeblock(text, cid=f"code-{prefix}-part-{num}")}
</section>""")
    return "".join(out)


parts_html = [render_parts(parts, EXPLAIN, "l1")]

ROUTE = [
    ("1", "reader.py", "Turn every file into labeled text", "done"),
    ("2", "verify.py", "Prove a quote is really in the document", "done"),
    ("3", "settings.py", "Read your settings and API key from .env", "done"),
    ("4", "schemas.py", "Data shapes the AI must fill (Pydantic)", "done"),
    ("5", "llm.py + fake.py", "Talk to Claude through LangChain", "now"),
    ("6", "prompts.py + cards.py", "One fact card per document", ""),
    ("7", "__main__.py", "Your terminal commands", ""),
    ("8", "crosscheck.py", "Compare documents in plain Python", ""),
    ("9", "story.py", "The running review story and verdict", ""),
    ("10", "score.py", "Grade a review against the answer key", ""),
    ("11", "ask.py", "Talk to the packet (the RAG part)", ""),
    ("12", "pipeline.py + app.py", "The Streamlit app", ""),
    ("13", "tools.py", "Agent tools the model can call (class)", ""),
]
TAGS = {"now": "<span class=here>You are here</span>", "done": "<span class=donetag>Done</span>"}
route_html = "".join(
    f'<li class="stop {state}"><span class="n"><span>{n}</span></span><span class="f">{e(f)}</span>'
    f'<span class="j">{e(j)}</span>{TAGS.get(state, "")}</li>'
    for n, f, j, state in ROUTE)

DEPS = [
    ("pypdf", "Reads the text out of PDF files", "Lesson 1"),
    ("python-docx", "Reads Word .docx files (paragraphs, headings, tables)", "Lesson 1"),
    ("openpyxl", "Reads Excel .xlsx files", "Lesson 1"),
    ("python-dotenv", "Loads your settings and API key from the .env file", "Lesson 3"),
    ("pydantic", "Defines the exact shape of data the AI must return", "Lesson 4"),
    ("langchain-core", "LangChain itself: messages and structured output", "Lesson 5"),
    ("langchain-anthropic", "LangChain's connection to Claude", "Lesson 5"),
    ("streamlit", "The app in your browser", "Lesson 12"),
    ("pytest", "Runs the tests that prove each part still works", "Along the way"),
]
deps_html = "".join(f"<tr><td><code>{e(p)}</code></td><td>{e(w)}</td><td class='nw'>{e(l)}</td></tr>" for p, w, l in DEPS)
requirements = "\n".join([
    "# my-packetcheck: the packages this project uses",
    "pypdf>=5.0", "python-docx>=1.2", "openpyxl>=3.1", "python-dotenv>=1.0", "pydantic>=2.7",
    "langchain-core>=0.3", "langchain-anthropic>=0.3", "streamlit>=1.40", "pytest>=8", "",
    "# Work laptop only, for the company AI gateway (OpenAI-compatible):",
    "# langchain-openai>=0.3", ""])

TREE = """my-packetcheck/
├── .venv/                  (made by python -m venv; never edit it)
├── requirements.txt
├── packetcheck/
│   ├── __init__.py         (an empty file: it makes this folder a "package")
│   ├── reader.py           <- Lesson 1
│   ├── verify.py           <- Lesson 2
│   ├── settings.py         <- Lesson 3
│   ├── schemas.py          <- Lesson 4
│   ├── llm.py              <- Lesson 5
│   └── fake.py             <- Lesson 5
├── tests/
│   ├── test_verify.py      <- Lesson 2
│   ├── test_settings.py    <- Lesson 3
│   ├── test_schemas.py     <- Lesson 4
│   └── test_llm.py         <- Lesson 5
├── .env.example            <- Lesson 3 (safe to share: no real key)
├── .env                    <- Lesson 3 (YOUR key: never share it)
├── .gitignore              <- Lesson 3
└── samples/
    ├── RC-DEMO-7741/       (the 13 synthetic packet files)
    ├── answer_key.json     (stays OUT of the packet folder)
    └── ANSWER_KEY.md"""

page = (HERE / "template.html").read_text(encoding="utf-8")
for key, value in {
    "{{ROUTE}}": route_html,
    "{{DEPS}}": deps_html,
    "{{REQUIREMENTS}}": codeblock(requirements, "none"),
    "{{TREE}}": codeblock(TREE, "none"),
    "{{PARTS}}": "".join(parts_html),
    "{{L2_PARTS}}": render_parts(parts2, EXPLAIN2, "l2"),
    "{{L2_LINES}}": str(len(code2.splitlines())),
    "{{L2_TEST}}": codeblock(test2, cid="code-l2-test"),
    "{{L2_TEST_LINES}}": str(len(test2.splitlines())),
    "{{L2_DEMO}}": codeblock(demo2, "none"),
    "{{L3_PARTS}}": render_parts(parts3, EXPLAIN3, "l3"),
    "{{L3_LINES}}": str(len(code3.splitlines())),
    "{{L3_TEST}}": codeblock(test3, cid="code-l3-test"),
    "{{L3_TEST_LINES}}": str(len(test3.splitlines())),
    "{{L3_DEMO}}": codeblock(demo3, "none"),
    "{{L3_ENV}}": codeblock(env_example, "none"),
    "{{L3_GITIGNORE}}": codeblock(gitignore, "none"),
    "{{L4_PARTS}}": render_parts(parts4, EXPLAIN4, "l4"),
    "{{L4_LINES}}": str(len(code4.splitlines())),
    "{{L4_TEST}}": codeblock(test4, cid="code-l4-test"),
    "{{L4_TEST_LINES}}": str(len(test4.splitlines())),
    "{{L4_DEMO}}": codeblock(demo4, "none"),
    "{{L4_SCHEMA}}": codeblock(schema4, "json"),
    "{{L5_PARTS}}": render_parts(parts5, EXPLAIN5, "l5"),
    "{{L5F_PARTS}}": render_parts(parts5f, EXPLAIN5F, "l5f"),
    "{{L5_LINES}}": str(len(code5.splitlines())),
    "{{L5F_LINES}}": str(len(code5f.splitlines())),
    "{{L5_TEST}}": codeblock(test5, cid="code-l5-test"),
    "{{L5_TEST_LINES}}": str(len(test5.splitlines())),
    "{{L5_PING}}": codeblock(ping5, "none"),
    "{{L5_CARD}}": codeblock(card5, "none"),
    "{{TABLE}}": codeblock(table, "none"),
    "{{LINES}}": str(len(code.splitlines())),
}.items():
    page = page.replace(key, value)
(HERE / "packetcheck-guide.html").write_text(page, encoding="utf-8")
for name, lesson_parts, source in [("reader.py", parts, code), ("verify.py", parts2, code2), ("settings.py", parts3, code3), ("schemas.py", parts4, code4), ("llm.py", parts5, code5), ("fake.py", parts5f, code5f)]:
    joined = "\n\n\n".join(p[2].rstrip() for p in lesson_parts) + "\n"
    print(f"copy-whole-file matches {name} exactly:", joined == source)
assert "{{" not in page, "a placeholder was left in the page"
print("parts:", [p[0] for p in parts], "| lines of code:", len(code.splitlines()), "| page bytes:", len(page))
