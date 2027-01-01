git clone git://git.code.sf.net/p/pinnacola/code pinnacola-code

Pinnacola 0.9.1 2027(c) by Robby Cerantola                   19/12/2026

Features
--------
  * Pinnacola cards game.
  * Multiplayer.
  * Multiplatform: runs on Linux, Windows, Mac OS, Android 
    


In brief
--------

Pinnacola is a multi user game, minimum 2 players needed, maximum 4.
First one terminal has to be started as Server by changing the mode in 'settings'.
Then the other terminals have to start as Clients in succession .
In 'settings' every client has to set a unique user name and the Server ip address
 to connect to.


Dependencies
------------

  
  * Python 3.8+ (Python 3.10–3.12 for maximum compatibility with Kivy 2.3 on all platforms)
  * Kivy 2.3.x
  * Twisted
  * xclip (for linux)
  * ffpyplayer   (to play music otherwise run with 'SDL_AUDIODRIVER=dummy python main.py' to avoid freezing on startup)



Optionally
----------

  * Buildozer (per creare l'APK Android)



Usage
-----

1) Install the dependencies listed above:

        pip install -r requirements.txt

2) On Linux / macOS run:

        python3 ./main.py

    It can be started from console in server mode by:

        python3 ./main.py -- -S

    (note space between -- and -S to override kivy arguments handling)
    or in client mode by:

        python3 ./main.py -- -C

    Open port 8123 for multiplayer!

3) On Windows 10/11:

        python main.py
        python main.py -- -S
        python main.py -- -C

4) On Android:
    Compile the sources using Buildozer with the included buildozer.spec:

        buildozer android debug

    It includes INTERNET, ACCESS_NETWORK_STATE and WAKE_LOCK permissions
    and uses Python 3, Kivy 2.3.0 and Twisted.

5) On macOS:
    Install Python 3, then run `pip install -r requirements.txt` and `python3 ./main.py`.
    (Open port 8123 in the macOS firewall if acting as Server.)



How to play
-------------

Rules, see: http://it.wikipedia.org/wiki/Pinnacola


The Pinnacola is played with 2 decks of 52 cards, in opposite pairs. 
The dealer (Server) distributes 13 or 15 cards each, the rest of the deck 
is placed at the center of the table and the first card turned out.
Each player in turn must draw a card from the deck or from the well, insert 
it between those in his hand, possibly dropping one or more combinations
and then discard a card.
While moving the cards, they are selected (frames turn red) and then can 
be dropped or deselected by pushing the appropriate button in the upper 
part of the screen.
By moving a card towards the discard zone, it will be discarded while
moving it outside the well, it will be picked up.  




Known Issues
------------

Work in progress
Simple game functionality, multiuser .
No rules checking yet.
Graphic interface incomplete.
Lot of debug informations
If android goes to sleep, you loose messages from server.
Very simple computer logic


Future development
------------------

Playing in pairs.
Turnament.
Playing against virtual players.



Thanks
------

to PlayOnLoop.com for the Intro loop music; 

to my grandparents Mario and Anna, who have taught me this game when 
I was a child.

to Gemini that helped me to update the code to Kivy 2.3.0 and newer versions .


