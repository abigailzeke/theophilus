"""What is one word in two spellings, in the scripts of India and their like.

One sign is brought to another, or left out, only in a script where no two
words are told apart by it, and each script is asked by itself. That one is so
is read from Lucene's published normaliser of its language, for Devanagari
and Telugu, and for the others from public word lists, where every two words
that differ in it alone are one: Punjabi, Gujarati, Kannada and Tibetan. In
Bengali, Assamese and Odia the two signs of a nasal are two sounds, and there
and in Punjabi a letter with a dot below is another letter, so that both stay
as they are."""

# What stands for a sign that makes no other word: for the second sign of a
# nasal the first, and for the dot below a letter nothing.
SIGNS = str.maketrans({
    "\u0901": "\u0902", "\u093c": "",         # Devanagari
    "\u0a70": "\u0a02",                       # Gurmukhi, Punjabi's
    "\u0a81": "\u0a82", "\u0abc": "",         # Gujarati
    "\u0c00": "\u0c02", "\u0c01": "\u0c02",   # Telugu
    "\u0cbc": "",                             # Kannada
    "\u0f83": "\u0f7e"})                      # Tibetan
