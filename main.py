#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#:PEP8 -W293

'''
Pinnacola        Copyright (c) 2014 2015 2016 - 2026 2027 by Robby Cerantola
=============================================================================

This is a basic pinnacola cards game, using kivy, the scatter widget,
the screenmanager widget and Twisted.

    This program is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    This program is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with this program.  If not, see <http://www.gnu.org/licenses/>.

'''

__version__ = '0.9.1'
# v 0.0 deck, userinterface
# v 0.1 simple net messages (Twisted), server only
# v 0.2 implement screen manager
# v 0.3 registra le carte calate
# v 0.4 multiple screens
# v 0.5 cleaning and debugging
# v 0.6 started client implementation
# v 0.7 beta playable in two players, no rules check yet (bugged!!)
# v 0.7b server ip selectable in settings
# v 0.8 multiplayer, no rules check yet BUGGED!!
# v 0.8.1 cleanup
# v 0.8.2 refactoring, 3 players
# v 0.8.3 android compatible, 4 players
# v 0.8.4 raspberry compatible, internationalization
# v 0.8.5 external kv file
# v 0.9.0 porting at Python 3, Kivy 2.3 and Twisted UTF-8 (Linux/Windows/macOS/Android)
# v 0.9.1 simple computer player
# v 0.9.2 cpu player cala e attacca cards

import os
import sys
import random
import re
import gettext
from os.path import abspath, dirname, join

import kivy
kivy.require('2.3.0')

from kivy.config import Config
from kivy.utils import platform
from kivy.resources import resource_add_path

BASE_DIR = dirname(abspath(__file__))
resource_add_path(BASE_DIR)

if platform not in ('android', 'ios'):
    Config.set('graphics', 'width', '800')
    Config.set('graphics', 'height', '480')


# install_twisted_reactor must be called before
# importing and using the reactor
from kivy.support import install_twisted_reactor
install_twisted_reactor()

from twisted.internet import error, reactor

if not hasattr(reactor, "_mainLoopShutdown"):
    reactor._mainLoopShutdown = getattr(
        reactor, "_uninstallHandler", lambda: None
    )

from twisted.internet.protocol import ClientFactory, Factory
from twisted.protocols.basic import LineReceiver

from kivy.app import App
from kivy.core.window import Window

from kivy.logger import Logger
from kivy.uix.scatter import Scatter
from kivy.properties import NumericProperty, StringProperty
from kivy.animation import Animation
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen, ScreenManager
from kivy.uix.anchorlayout import AnchorLayout
from kivy.lang import Builder, Observable
from kivy.core.audio import SoundLoader
from kivy.clock import Clock

language = 'it'  # default language on first start up

DEBUG = 1                 # set to 1 to get extra debug info

PLAYERS = 4
DISCARDX = 260
DISCARDY = 242            # centrata verticalmente dentro discardzone.png (y=245, h=80)
DISCARD_SCALE = 0.7
DISCARD_STEP = 12         # mostra solo valore e seme nell'angolo in alto a sinistra
DISCARD_ZONE_WIDTH = 400
GAMEMODE = None           # can be 'Server' or 'Client'
SERVER = ''
PORT = 8123               # Twisted connection port
CONNECTION = {}           # Twisted connections instances
NAMES = []                # NAMES stores only the other players names (no server name included!)
DECKINSTANCE = None
PLAYERINSTANCE = {}       # Players instances including local one
SELCARDS = []
max_cards = 13
sm = None


class Lang(Observable):
    def __init__(self, defaultlang):
        super().__init__()
        self.observers = []
        self._gettext = None
        self.lang = defaultlang
        self.switch_lang(self.lang)

    def _(self, text):
        if self._gettext is None:
            return text
        return self._gettext(text)

    def fbind(self, name, func, args, **kwargs):
        if name == "_":
            entry = (func, args, kwargs)
            if entry not in self.observers:
                self.observers.append(entry)
        else:
            return super().fbind(name, func, args, **kwargs)

    def funbind(self, name, func, args, **kwargs):
        if name == "_":
            key = (func, args, kwargs)
            if key in self.observers:
                self.observers.remove(key)
        else:
            return super().funbind(name, func, args, **kwargs)

    def switch_lang(self, lang):
        # get the right locales directory, and instantiate gettext
        self.lang = lang
        locale_dir = join(BASE_DIR, 'data', 'locales')
        locales = gettext.translation(
            'pinnacola', locale_dir, languages=[lang], fallback=True
        )
        self._gettext = locales.gettext

        # update all the kv rules attached to this text
        for func, largs, kwargs in self.observers:
            func(largs, None, None)


tr = Lang(language)  # instantiate current language

# Load external kv file using absolute path for cross-platform compatibility
Builder.load_file(join(BASE_DIR, 'pinnacola1.kv'))


class Deck:
    '''Create cards' deck in memory using the following convention:
        1 to 13 number of card, and f for flower, p for spades, q for diamonds
        and c for hearts, 0-1.. number of deck.
        Manage the methods to use the deck.
    '''
    # assign to every card some points
    points_table = {
        '1': 15, '2': 5, '3': 5, '4': 5, '5': 5, '6': 5, '7': 10,
        '8': 10, '9': 10, '10': 10, '11': 10, '12': 10, '13': 10, 'j': 30
    }

    def __init__(self, app, n_mazzi=1):
        '''initialize the cards deck'''
        self.n_mazzi = n_mazzi
        self.deck = []
        self.ontable = []
        semi = ['q', 'c', 'p', 'f']
        self.app = app

        for volte in range(self.n_mazzi):  # how many decks are used
            for a in semi:
                for i in range(1, 14):
                    tmp = '%s%s%s' % (i, a, volte)
                    self.deck.append(tmp)
            # add jokers
            self.deck.extend(['jr%s' % volte, 'jn%s' % volte])

        self.shufflecards()

    def shufflecards(self):
        '''Shuffle the cards in the deck'''
        random.shuffle(self.deck)

    def pickacard(self):
        '''Get a card randomly from deck'''
        if len(self.deck) > 0:
            sel = random.choice(self.deck)
            self.deck.remove(sel)
        else:
            sel = ""
        return sel

    def allcards(self):
        '''return all the cards in the deck'''
        return self.deck

    def pit(self):
        '''return all the cards that were discarded'''
        return self.ontable

    def put_ontable(self, card):
        '''Discard in the pit'''
        self.ontable.append(card)

    def pick_fromtable(self, card):
        '''Draw a card from pit'''
        try:
            self.ontable.remove(card)
        except ValueError:
            print('Some error, the card you wish to remove is not on table!')

    def value(self, card):
        return card[:-1]

    def number(self, card):
        return card[:-2]

    def seed(self, card):
        return card[:-1][-1]


class Player:
    counter = 0

    def __init__(self, name, place=0):
        global NAMES
        if DEBUG:
            print(NAMES, len(NAMES), Player.counter)
        # refresh also name in main screen
        screennames = ['pinnacolabackground', 'player2', 'player3', 'player4']
        if GAMEMODE == "Server":
            if len(NAMES) == 1:
                sm.get_screen('pinnacolabackground').gamer2 = name
            if len(NAMES) == 2:
                sm.get_screen('pinnacolabackground').gamer3 = name
            if len(NAMES) == 3:
                sm.get_screen('pinnacolabackground').gamer4 = name

        if GAMEMODE == "Client" and len(NAMES) == 0:
            screennames = ['pinnacolabackground', 'player4', 'player2', 'player3']
            if Player.counter == 1:
                sm.get_screen('pinnacolabackground').gamer4 = name
            if Player.counter == 2:
                sm.get_screen('pinnacolabackground').gamer2 = name
            if Player.counter == 3:
                sm.get_screen('pinnacolabackground').gamer3 = name
        if GAMEMODE == "Client" and len(NAMES) == 1:
            screennames = ['pinnacolabackground', 'player3', 'player4', 'player2']
            if Player.counter == 1:
                sm.get_screen('pinnacolabackground').gamer3 = name
            if Player.counter == 2:
                sm.get_screen('pinnacolabackground').gamer4 = name
            if Player.counter == 3:
                sm.get_screen('pinnacolabackground').gamer2 = name
        if GAMEMODE == "Client" and len(NAMES) == 2:
            screennames = ['pinnacolabackground', 'player4', 'player2', 'player3']
            if Player.counter == 1:
                sm.get_screen('pinnacolabackground').gamer4 = name
            if Player.counter == 2:
                sm.get_screen('pinnacolabackground').gamer2 = name
            if Player.counter == 3:
                sm.get_screen('pinnacolabackground').gamer3 = name

        self.positions = [10, 60, 110, 160, 210, 260, 310]  # posizioni automatiche delle carte calate
        self.hand = []
        self.down = []
        self.points = 0
        self.name = name
        self._nr = None
        # assign a screen to each player
        if place == 0:
            idx = min(Player.counter, len(screennames) - 1)
            self.screen = screennames[idx]
        else:
            idx = min(place, len(screennames) - 1)
            self.screen = screennames[idx]

        Player.counter += 1

        self.pos = 1  # successiva posizione libera per calare le carte

        # assign a name to each player
        sm.get_screen(self.screen).gamer = name
        if DEBUG:
            print(tr._("Created player instance "), name)

    def gamername(self, n):
        return 'none' if len(NAMES) < 2 else NAMES[n - 1]

    def addcard(self, card):
        self.hand.append(card)

    def deletecard(self, card):
        try:
            self.hand.remove(card)
        except ValueError:
            print(
                'Some error, the card you wish to remove is not in player '
                'hand, not removing again.'
            )

    def playcard(self, card):
        self.hand.remove(card)

    @property
    def left(self):
        return len(self.hand) if self._nr is None else self._nr

    def putdown(self, cards):
        self.down.append(list(cards))
        # calculate player's points
        for card in cards:
            self.addpoints(card)

    def addpoints(self, card):
        key = card[:-2]
        if key in Deck.points_table:
            self.points += int(Deck.points_table[key])
            if DEBUG:
                print("CardPoint", card)


class Picture(Scatter):
    '''Picture is the class that will show the cards with a white border and a
    shadow. Everything visual is inside the <Picture> rule in pinnacola1.kv.
    The source property is the filename/atlas entry to show.
    '''
    source = StringProperty('')
    card = StringProperty('')
    selected = StringProperty('')   # to store information about selection
    condition = StringProperty('')  # information about being in the pit
    c = NumericProperty(1)          # to store information about border colour


# declare screens
class PinnacolaBackground(Screen):
    ver = __version__
    points = NumericProperty(0)
    info = StringProperty(tr._("Welcome!"))
    gamer2 = StringProperty('2')
    gamer3 = StringProperty('3')
    gamer4 = StringProperty('4')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)


class IntroScreen(Screen):
    ver = __version__
    string = "Pinnacola %s" % ver
    info = StringProperty(string)

    def on_info(self, instance, value):
        pass


class RulesScreen(Screen):
    '''Introduzione al gioco'''
    rulestxt = StringProperty('')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.load_rules(language)

    def on_pre_enter(self, *args):
        self.load_rules(language)

    def load_rules(self, lang):
        # load rules text in proper language
        rulesfile = join(BASE_DIR, "rules" + str(lang) + ".txt")
        try:
            with open(rulesfile, "r", encoding="utf-8") as myfile:
                self.rulestxt = myfile.read()
        except OSError:
            self.rulestxt = tr._("Rules file not found !")


class SettingsScreen(Screen):
    pass


class Player2Screen(Screen):
    ver = __version__
    points = NumericProperty(0)
    gamer = StringProperty("not connected")


class Player3Screen(Player2Screen):
    pass


class Player4Screen(Player2Screen):
    pass


class PinnacolaApp(App):
    icon = join(BASE_DIR, 'pinnaicon.png')  # define icon
    player = {}  # needed to bind screen buttons to app functions

    # client side connection
    connection = None
    picture = None
    cards_server = []
    # cards currently selected
    selcards = []
    currentDeck = None
    sound = None
    cpu_name = 'Computer'
    cpu_active = False
    turn = 'Local'
    _cpu_event = None
    draw_source = None  # None, 'deck' (max 1 carta), o 'pit' (1 o più carte)
    drawn_count = 0     # carte pescate nel turno corrente

    lang = StringProperty(language)  # set default language

    def on_lang(self, instance, lang):
        tr.switch_lang(lang)

    def on_pause(self):
        return True

    def on_start(self):
        pass

    def stop_intro_music(self):
        if self.sound:
            self.sound.stop()

    def _cancel_cpu_event(self):
        if self._cpu_event is not None:
            self._cpu_event.cancel()
            self._cpu_event = None

    def on_window_close(self, *args):
        self._cancel_cpu_event()
        # Ferma il reactor di Twisted mentre il contesto Kivy è ancora vivo
        try:
            if reactor.running:
                reactor.stop()
        except error.ReactorNotRunning:
            pass
        # Lascia che Kivy chiuda normalmente la finestra
        return False

    def on_stop(self):
        self._cancel_cpu_event()
        # Chiude eventuali connessioni/task pendenti e forza un'uscita pulita
        # se thread nativi (SDL2 / Twisted / audio) restano appesi in Python 3.14
        try:
            if reactor.running:
                reactor.stop()
        except error.ReactorNotRunning:
            pass
        finally:
            os._exit(0)

    def build(self):
        global max_cards, GAMEMODE, SERVER, PLAYERINSTANCE, language
        
        Window.bind(on_request_close=self.on_window_close)

        # load configurations from ini file
        if DEBUG:
            print("About to load configuration....")
        config = self.config
        max_cards = int(config.get('section1', 'max_cards'))
        if GAMEMODE is None:
            GAMEMODE = config.get('section1', 'gamemode')
            sm.get_screen('intro').info = "%s mode," % GAMEMODE + tr._(" waiting for connections..")
        self.playername = config.get('section1', 'name')
        SERVER = config.get('section1', 'serverip')
        # card y position, discarded flag and turn draw state
        self.numDiscarded = self.oldvalue = self.flag = 0
        self.oldinstance = None
        self.draw_source = None
        self.drawn_count = 0

        intromusic = int(config.get('section1', 'intromusic'))

        language = config.get('section1', 'language')  # set language from ini file
        tr.switch_lang(language)
        sm.get_screen('rules').load_rules(language)

        self.sound = SoundLoader.load(join(BASE_DIR, 'music', 'intro.mp3'))
 
        if DEBUG:
            print("About to play intro music....")
        if self.sound and intromusic:
            self.sound.loop = True
            self.sound.play()

        # create global instance for local player to be called from everywhere
        PLAYERINSTANCE['Local'] = Player(self.playername)

        if GAMEMODE == "Server":
            # start server
            reactor.listenTCP(PORT, ChatFactory(self))
            if DEBUG:
                print("Twisted server listening on port %s \n" % PORT)
            self.startplay(sm.get_screen('pinnacolabackground'))

        if GAMEMODE == "Client":
            # start client
            self.connect_to_server()

        return sm

    def startplay(self, root):
        '''Prepare game'''
        if DEBUG:
            print("About to prepare the game....")
        global DECKINSTANCE, PLAYERINSTANCE
        # create instance for current deck
        DECKINSTANCE = self.currentDeck = Deck(self, 2)  # use 2 decks of 52 cards

        self.player[0] = PLAYERINSTANCE['Local']  # bind screen buttons to PLAYERINSTANCE
        self.draw_source = None
        self.drawn_count = 0

        # disposition of cards on start screen
        cy = [50, 53, 55, 60, 70, 75, 80, 85, 80, 75, 70, 60, 55, 53, 50]
        cx = 0
        rot = 0

        for i in range(max_cards):
            if GAMEMODE == "Server":
                entry = self.currentDeck.pickacard()
            else:
                # display cards received from Server
                if i >= len(self.cards_server):
                    break
                entry = self.cards_server[i]

            cx += 25
            card_y = cy[i] - 120 if i < len(cy) else cy[-1] - 120

            PLAYERINSTANCE['Local'].addcard(entry)
            try:
                # load the image
                picture = Picture(
                    source='atlas://decks/cards/%s' % entry[:-1],
                    rotation=int(rot),
                    x=200 + cx,
                    y=card_y,
                    card=entry,
                )
            except Exception:
                Logger.exception('Pictures: Unable to load card %s from atlas', entry[:-1])
                continue

            picture.bind(pos=self.callback_pos)
            picture.bind(on_touch_down=self.callback_touch)
            # add to the main field
            root.add_widget(picture)

        # Put first card in the pit
        if GAMEMODE == "Server":
            entry = self.currentDeck.pickacard()
            if entry:
                self.currentDeck.put_ontable(entry)
                self.show_pit(entry, root)
            if not CONNECTION:
                self.setup_cpu_player()

    def setup_cpu_player(self):
        '''Attiva il giocatore Computer quando non ci sono client Twisted connessi.'''
        global PLAYERINSTANCE
        if GAMEMODE != "Server" or CONNECTION or self.currentDeck is None:
            return
        if self.cpu_name in PLAYERINSTANCE:
            self.cpu_active = True
            return
        cpu = Player(self.cpu_name, place=1)
        PLAYERINSTANCE[self.cpu_name] = cpu
        sm.get_screen('pinnacolabackground').gamer2 = self.cpu_name
        sm.get_screen('player2').gamer = self.cpu_name
        for _ in range(max_cards):
            entry = self.currentDeck.pickacard()
            if not entry:
                break
            cpu.addcard(entry)
        self.cpu_active = True
        self.turn = 'Local'
        sm.get_screen('pinnacolabackground').info = (
            "Tuo turno (vs %s, %d carte)" % (self.cpu_name, cpu.left)
        )
        if DEBUG:
            print("CPU player activated:", self.cpu_name, "cards:", cpu.left)

    def disable_cpu_player(self):
        '''Disattiva il Computer quando si connette un giocatore esterno.'''
        global PLAYERINSTANCE
        self._cancel_cpu_event()
        if not self.cpu_active and self.cpu_name not in PLAYERINSTANCE:
            return
        cpu = PLAYERINSTANCE.pop(self.cpu_name, None)
        if cpu is not None and self.currentDeck is not None:
            self.currentDeck.deck.extend(cpu.hand)
            self.currentDeck.shufflecards()
            Player.counter = max(1, Player.counter - 1)
        self.cpu_active = False
        self.turn = 'Local'
        if DEBUG:
            print("CPU player disabled (external player connected)")

    def start_cpu_turn(self):
        '''Avvia il turno automatico del Computer con un breve ritardo.'''
        if GAMEMODE != "Server" or not self.cpu_active or CONNECTION:
            return
        if self.cpu_name not in PLAYERINSTANCE or self.currentDeck is None:
            return
        self._cancel_cpu_event()
        self.turn = self.cpu_name
        sm.get_screen('pinnacolabackground').info = "Turno del %s..." % self.cpu_name
        self._cpu_event = Clock.schedule_once(self.cpu_draw_step, 0.8)

    def find_cpu_sets(self, hand):
        '''Trova combinazioni di 3 o 4 carte con stesso numero e seme diverso.'''
        by_number = {}
        for card in hand:
            if not card or card.startswith('j') or len(card) < 3:
                continue
            number = card[:-2]
            suit = card[:-1][-1]
            suits = by_number.setdefault(number, {})
            if suit not in suits:
                suits[suit] = card
        sets = []
        for suits in by_number.values():
            if len(suits) >= 3:
                sets.append(list(suits.values())[:4])
        return sets

    def _find_attach_target(self, card, groups):
        '''Restituisce (idx, new_group) se `card` può essere attaccata a un gruppo calato.'''
        if not card:
            return None
        for idx, group in enumerate(groups):
            candidate_end = list(group) + [card]
            if self.check_if_valid(candidate_end):
                return (idx, candidate_end)
            candidate_start = [card] + list(group)
            if self.check_if_valid(candidate_start):
                return (idx, candidate_start)
        return None

    def has_cpu_stick(self, cpu):
        '''Verifica se il Computer ha almeno una carta attaccabile alle sue calate.'''
        if cpu is None or not cpu.down or not cpu.hand:
            return False
        for card in cpu.hand:
            if self._find_attach_target(card, cpu.down) is not None:
                return True
        return False

    def cpu_draw_step(self, dt):
        '''Il Computer pesca una carta dal mazzo.'''
        self._cpu_event = None
        if not self.cpu_active or CONNECTION or self.currentDeck is None:
            self.turn = 'Local'
            return
        cpu = PLAYERINSTANCE.get(self.cpu_name)
        if cpu is None:
            self.turn = 'Local'
            return
        screen = sm.get_screen('pinnacolabackground')
        entry = self.currentDeck.pickacard()
        if entry == "":
            screen.info = "Mazzo esaurito! Fine partita."
            self.turn = 'Local'
            return
        cpu.addcard(entry)
        screen.info = "%s pesca una carta (%d in mano)..." % (self.cpu_name, cpu.left)
        if DEBUG:
            print("CPU drew:", entry, "hand size:", cpu.left)
        if self.find_cpu_sets(cpu.hand):
            self._cpu_event = Clock.schedule_once(self.cpu_drop_step, 0.8)
        elif self.has_cpu_stick(cpu):
            self._cpu_event = Clock.schedule_once(self.cpu_stick_step, 0.8)
        else:
            self._cpu_event = Clock.schedule_once(self.cpu_discard_step, 0.8)

    def cpu_drop_step(self, dt):
        '''Il Computer cala sulla tavola eventuali tris o poker di semi diversi.'''
        self._cpu_event = None
        if not self.cpu_active or CONNECTION or self.currentDeck is None:
            self.turn = 'Local'
            return
        cpu = PLAYERINSTANCE.get(self.cpu_name)
        screen = sm.get_screen('pinnacolabackground')
        if cpu is None:
            self.turn = 'Local'
            return
        sets = self.find_cpu_sets(cpu.hand)
        dropped_labels = []
        saved_sel = list(self.selcards)
        for group in sets:
            if not self.check_if_valid(group):
                continue
            for card in group:
                cpu.deletecard(card)
            self.syncplayer(self.cpu_name, group, len(cpu.hand))
            # Mantiene cpu.left sincronizzato con len(cpu.hand) ai turni successivi
            cpu._nr = None
            dropped_labels.append(" ".join(c[:-1] for c in group))
            if DEBUG:
                print("CPU dropped:", group, "points:", cpu.points, "left:", cpu.left)
        self.selcards = saved_sel
        if not cpu.hand:
            if dropped_labels:
                screen.info = "%s cala %s e finisce le carte! (punti: %d)" % (
                    self.cpu_name, ", ".join(dropped_labels), cpu.points
                )
            else:
                screen.info = "%s ha finito le carte!" % self.cpu_name
            self.turn = 'Local'
            return
        next_step = self.cpu_stick_step if self.has_cpu_stick(cpu) else self.cpu_discard_step
        if dropped_labels:
            screen.info = "%s cala: %s (punti: %d)..." % (
                self.cpu_name, ", ".join(dropped_labels), cpu.points
            )
            self._cpu_event = Clock.schedule_once(next_step, 1.0)
        else:
            self._cpu_event = Clock.schedule_once(next_step, 0.4)

    def cpu_stick_step(self, dt):
        '''Il Computer attacca (stick) le carte compatibili alle proprie calate.'''
        self._cpu_event = None
        if not self.cpu_active or CONNECTION or self.currentDeck is None:
            self.turn = 'Local'
            return
        cpu = PLAYERINSTANCE.get(self.cpu_name)
        screen = sm.get_screen('pinnacolabackground')
        if cpu is None:
            self.turn = 'Local'
            return
        attached_labels = []
        group_xs = getattr(cpu, 'group_x', [])
        changed = True
        while changed and cpu.hand and cpu.down:
            changed = False
            for card in list(cpu.hand):
                target = self._find_attach_target(card, cpu.down)
                if target is None:
                    continue
                idx, new_group = target
                cpu.down[idx] = new_group
                cpu.deletecard(card)
                cpu.addpoints(card)
                cpu._nr = None
                if idx < len(group_xs):
                    x = group_xs[idx]
                else:
                    x = cpu.positions[(idx + 1) % len(cpu.positions)]
                y = 180 - (20 * len(new_group))
                self.putonscreen(card, cpu.screen, 100, 100, x, y, bind_pos=False)
                self.animation(card, cpu.screen)
                sm.get_screen(cpu.screen).points = cpu.points
                attached_labels.append(card[:-1])
                changed = True
                if DEBUG:
                    print("CPU stuck:", card, "to group", idx, "points:", cpu.points, "left:", cpu.left)
        if not cpu.hand:
            if attached_labels:
                screen.info = "%s attacca %s e finisce le carte! (punti: %d)" % (
                    self.cpu_name, ", ".join(attached_labels), cpu.points
                )
            else:
                screen.info = "%s ha finito le carte!" % self.cpu_name
            self.turn = 'Local'
            return
        if attached_labels:
            screen.info = "%s attacca: %s (punti: %d)..." % (
                self.cpu_name, ", ".join(attached_labels), cpu.points
            )
            self._cpu_event = Clock.schedule_once(self.cpu_discard_step, 1.0)
        else:
            self._cpu_event = Clock.schedule_once(self.cpu_discard_step, 0.4)

    def cpu_discard_step(self, dt):
        '''Il Computer scarta una carta dalla mano nel pozzo.'''
        self._cpu_event = None
        if not self.cpu_active or CONNECTION or self.currentDeck is None:
            self.turn = 'Local'
            return
        cpu = PLAYERINSTANCE.get(self.cpu_name)
        screen = sm.get_screen('pinnacolabackground')
        if cpu is None or not cpu.hand:
            screen.info = "%s ha finito le carte!" % self.cpu_name
            self.turn = 'Local'
            return
        card = random.choice(cpu.hand)
        cpu.deletecard(card)
        self.currentDeck.put_ontable(card)
        self.numDiscarded += 1
        self.show_pit(card, screen)
        self.turn = 'Local'
        if cpu.left == 0:
            screen.info = "%s scarta %s e finisce le carte!" % (self.cpu_name, card[:-1])
        else:
            screen.info = "%s scarta %s (%d carte). Tuo turno!" % (
                self.cpu_name, card[:-1], cpu.left
            )
        if DEBUG:
            print("CPU discarded:", card, "hand size:", cpu.left)

    def get_pit_pos(self, index, total=None):
        '''Restituisce la posizione allineata nel pozzo per la carta `index`.'''
        card_w = 84 * DISCARD_SCALE
        max_span = DISCARD_ZONE_WIDTH - card_w
        if total is None:
            total = len(self.currentDeck.ontable) if self.currentDeck else index + 1
        if total > 1 and (total - 1) * DISCARD_STEP > max_span:
            step = max_span / (total - 1)
        else:
            step = DISCARD_STEP
        return (DISCARDX + index * step, DISCARDY)

    def _animate_to_pit(self, widget, target_pos, rebind_cb=None):
        '''Sposta/allinea una carta nel pozzo evitando di riattivare callback_pos.'''
        tx, ty = target_pos
        widget.unbind(pos=self.callback_pos)
        Animation.cancel_all(widget)
        anim = Animation(x=tx, y=ty, rotation=0, scale=DISCARD_SCALE, duration=0.2, t='out_back')

        def on_done(anim_obj, inst):
            inst.pos = (tx, ty)
            inst.rotation = 0
            inst.scale = DISCARD_SCALE
            if rebind_cb is not None:
                rebind_cb()
            else:
                inst.bind(pos=self.callback_pos)

        anim.bind(on_complete=on_done)
        anim.start(widget)

    def layout_pit(self, animate_card=None):
        '''Riallinea tutte le carte del pozzo in ordine cronologico.'''
        if self.currentDeck is None:
            return
        root = sm.get_screen('pinnacolabackground')
        pit_cards = self.currentDeck.ontable
        total = len(pit_cards)
        pit_widgets = {
            child.card: child
            for child in root.children
            if getattr(child, 'condition', None) == 'pit'
        }
        for idx, card_id in enumerate(pit_cards):
            widget = pit_widgets.get(card_id)
            if widget is None:
                continue
            target_pos = self.get_pit_pos(idx, total)
            # Mantiene la carta appena scartata sopra le precedenti
            if card_id == animate_card:
                root.remove_widget(widget)
                root.add_widget(widget)
                self._animate_to_pit(widget, target_pos)
            else:
                widget.unbind(pos=self.callback_pos)
                Animation.cancel_all(widget)
                widget.pos = target_pos
                widget.rotation = 0
                widget.scale = DISCARD_SCALE
                widget.bind(pos=self.callback_pos)

    def show_pit(self, entry, root):
        '''show cards on pit, suitable for Server and Client'''
        if self.currentDeck is not None and entry in self.currentDeck.ontable:
            idx = self.currentDeck.ontable.index(entry)
            total = len(self.currentDeck.ontable)
        else:
            idx = max(0, self.numDiscarded)
            total = idx + 1
        px, py = self.get_pit_pos(idx, total)
        try:
            # load the image
            picture = Picture(
                source='atlas://decks/cards/%s' % entry[:-1],
                rotation=0,
                x=px,
                y=py,
                scale=DISCARD_SCALE,
                card=entry,
                condition='pit',
            )
        except Exception:
            Logger.exception('Pictures: Unable to load card %s from atlas', entry[:-1])
            return

        picture.pos = (px, py)
        picture.bind(pos=self.callback_pos)
        picture.bind(on_touch_down=self.callback_touch)
        root.add_widget(picture)
        self.layout_pit()

    def _is_local_turn(self):
        '''Restituisce True se il giocatore locale può eseguire mosse di turno.'''
        return not (self.cpu_active and self.turn == self.cpu_name)

    def _return_card(self, instance, target_pos):
        '''Riporta una carta alla posizione originale quando la mossa non è consentita.'''
        tx, ty = target_pos
        instance.unbind(pos=self.callback_pos)
        Animation.cancel_all(instance)
        anim = Animation(x=tx, y=ty, rotation=0, duration=0.2, t='out_back')

        def on_done(anim_obj, inst):
            inst.pos = (tx, ty)
            inst.rotation = 0
            inst.bind(pos=self.callback_pos)
            self.flag = 0

        anim.bind(on_complete=on_done)
        anim.start(instance)

    def showcard(self, stat=0):
        """pick a card from local or remote deck and show on table"""
        screen = sm.get_screen('pinnacolabackground')
        if not self._is_local_turn():
            screen.info = "Aspetta il turno del %s!" % self.cpu_name
            return None
        if self.draw_source == 'deck':
            screen.info = "Hai già pescato una carta dal mazzo in questo turno!"
            return None
        if self.draw_source == 'pit':
            screen.info = "Hai già pescato dal pozzo: non puoi pescare dal mazzo!"
            return None
        screen.info = ""
        if GAMEMODE == "Server":
            entry = self.currentDeck.pickacard()
            if entry != "":
                PLAYERINSTANCE['Local'].addcard(entry)
                self.draw_source = 'deck'
                self.drawn_count = 1
                screen.info = "Hai pescato dal mazzo. Ora puoi calare o scartare una carta."
                if DEBUG:
                    print('Player 0 hand:', PLAYERINSTANCE['Local'].hand)
                return self.putonscreen(entry)
            else:
                screen.info = "No more cards on Deck"
                return None
        if GAMEMODE == "Client":
            self.draw_source = 'deck'
            self.drawn_count = 1
            self.climsg_pickacard()
            return None

    def putonscreen(self, entry, screen='pinnacolabackground', xi=200, yi=200, xf=300, yf=50, bind_pos=True):
        '''Show the picked card on proper screen and coordinates'''
        try:
            # load the image
            picture = Picture(
                source='atlas://decks/cards/%s' % entry[:-1],
                scale=0.7,
                do_rotation=False,
                x=xi,
                y=yi,
                card=entry,
            )

            anim = Animation(x=xf, y=yf, scale=1)
            anim.start(picture)
            if bind_pos:
                def picbind(dt, picture=picture):
                    # helper function to bind on pos after an animation takes place
                    picture.bind(pos=self.callback_pos)

                # binding to callback_pos after animation is completed
                Clock.schedule_once(picbind, 2)
                picture.bind(on_touch_down=self.callback_touch)
            # add to the main field
            sm.get_screen(screen).add_widget(picture)
        except Exception:
            Logger.exception('Pictures: Unable to load card %s from atlas', entry)
            return None
        if bind_pos:
            self.selcards = []
        return picture

    def attach(self, player):
        '''Add a card to on table cards to get more points'''
        def common(card):
            player.deletecard(card)
            player.addpoints(card)
            self.animation(card)
            sm.get_screen('pinnacolabackground').points = player.points

        # get selected card
        if len(self.selcards) == 1:
            cardtoattach = self.selcards[0]
            # find where to add without mutating existing groups on failure
            for idx, group in enumerate(player.down):
                candidate_end = list(group) + [cardtoattach]
                if self.check_if_valid(candidate_end):
                    player.down[idx] = candidate_end
                    common(cardtoattach)
                    break
                candidate_start = [cardtoattach] + list(group)
                if self.check_if_valid(candidate_start):
                    if DEBUG:
                        print("Found", candidate_start)
                    player.down[idx] = candidate_start
                    common(cardtoattach)
                    break
        else:
            sm.get_screen('pinnacolabackground').info = "Only attach a card at a time, please...."

    def putontable(self, player):
        '''cancella dalla mano le carte calate in tavola'''
        screen = sm.get_screen('pinnacolabackground')
        screen.info = ""
        if DEBUG:
            print('Put on table', self.selcards)
        if len(self.selcards) >= 3:
            a = self.check_if_valid(self.selcards)
            if a:
                dropped = list(self.selcards)
                player.putdown(dropped)  # aggiorna carte scoperte
                for i in dropped:
                    player.deletecard(i)
                    self.animation(i)
                if GAMEMODE == "Client":
                    self.climsg_dropped(dropped)
                if GAMEMODE == "Server":
                    self.srvmsg_dropped(dropped)
            else:
                if DEBUG:
                    print("Invalid")
                screen.info = "Invalid"
            self.unselectall()
            # refresh player's screen
            screen.points = player.points
        else:
            screen.info = 'Select minimum 3 cards !!'

    def build_config(self, config):
        """create configuration file"""
        config.add_section('section1')
        config.set('section1', 'max_cards', '13')
        config.set('section1', 'gamemode', 'Server')
        config.set('section1', 'name', '')
        config.set('section1', 'serverip', '')
        config.set('section1', 'intromusic', '1')
        config.set('section1', 'language', 'en')

    def build_settings(self, settings):
        """create configuration panel"""
        jsondata = """[
                {"type": "title",
                "title": "Config Pinnacola"},

                {"type": "string",
                "title": "Player Id",
                "desc": "Player name",
                "section": "section1",
                "key": "name"},

                {"type": "options",
                "title": "Start cards",
                "desc": "Number of cards in hand that we start with",
                "section": "section1",
                "key": "max_cards",
                "options": ["13", "15"]},

                {"type": "options",
                "title": "Play mode",
                "desc": "Act as Server or client",
                "section": "section1",
                "key": "gamemode",
                "options": ["Server", "Client"]},

                {"type": "string",
                "title": "Server ip",
                "desc": "When playing as a client, this is the server ip address to connect to.",
                "section": "section1",
                "key": "serverip"},

                {"type": "bool",
                "title": "Intro music",
                "desc": "Play music in intro screen.",
                "section": "section1",
                "key": "intromusic"},

                {"type": "options",
                "title": "Language",
                "desc": "Choose your favourite language",
                "section": "section1",
                "key": "language",
                "options": ["en", "it"]}
                   ]"""

        settings.add_json_panel('Pinnacola', self.config, data=jsondata)

    def on_config_change(self, config, section, key, value):
        global SERVER, GAMEMODE, language, max_cards
        if config is not self.config:
            return
        token = (section, key)
        if token == ('section1', 'max_cards'):
            max_cards = int(value)
        if token == ('section1', 'gamemode'):
            GAMEMODE = value
        if token == ('section1', 'serverip'):
            SERVER = value
            if GAMEMODE == "Client" and SERVER:
                self.connect_to_server()
        if token == ('section1', 'intromusic'):
            if self.sound:
                if value == "0":
                    self.sound.stop()
                if value == "1":
                    self.sound.loop = True
                    self.sound.play()
        if token == ('section1', 'language'):
            language = value
            if DEBUG:
                print(language)
            tr.switch_lang(language)
            sm.get_screen('rules').load_rules(language)

    def callback_pos(self, instance, value):
        # se la carta viene trascinata nella discard zone allora viene scartata
        # se viene trascinata fuori dalla discard zone allora viene pescata
        def rebind(dt, inst=instance):
            # helper function to rebind to changes on pos after an animation
            inst.bind(pos=self.callback_pos)

        card = instance.card
        instance.selected = 'yes'

        if card not in self.selcards:
            self.selcards.append(card)
            if DEBUG:
                print("Selected", self.selcards)
            instance.c = .2  # change property c -> color

        if self.currentDeck is None:
            return

        # scarta una carta nel pozzo
        if value[1] > DISCARDY - 30 and value[0] > 200 and self.flag == 0 and instance.condition != 'pit':
            screen = sm.get_screen('pinnacolabackground')
            origin = getattr(instance, '_drag_origin', (300, 50))
            if not self._is_local_turn():
                self.flag = 1
                self.unselectall()
                screen.info = "Aspetta il turno del %s!" % self.cpu_name
                self._return_card(instance, origin)
                return
            if self.draw_source is None:
                self.flag = 1
                self.unselectall()
                screen.info = "Devi prima pescare una carta dal mazzo o dal pozzo!"
                self._return_card(instance, origin)
                return
            if DEBUG:
                print('Discarded', card)
            self.currentDeck.put_ontable(card)  # aggiunge al pozzo
            PLAYERINSTANCE['Local'].deletecard(card)  # toglie al giocatore
            instance.selected = 'no'
            instance.condition = 'pit'
            self.numDiscarded += 1
            self.flag = 1
            self.draw_source = None
            self.drawn_count = 0
            self.unselectall()
            # porta la carta in cima e riallinea tutte le carte del pozzo
            self.layout_pit(animate_card=card)
            if GAMEMODE == "Server":
                self.msg_sendontable(card)  # inform clients
                if self.cpu_active and not CONNECTION and self.turn != self.cpu_name:
                    self.start_cpu_turn()
            else:
                self.climsg_send("DISCARDED " + card)  # inform server

            if DEBUG:
                print("Pit:", self.currentDeck.ontable)
                print("On Hand:", PLAYERINSTANCE['Local'].hand)

        # pesca una carta fuori dal pozzo
        if instance.condition == 'pit' and value[1] < 200 and self.flag == 0:
            screen = sm.get_screen('pinnacolabackground')
            if not self._is_local_turn():
                self.flag = 1
                self.unselectall()
                screen.info = "Aspetta il turno del %s!" % self.cpu_name
                self.layout_pit()
                self.flag = 0
                return
            if self.draw_source == 'deck':
                self.flag = 1
                self.unselectall()
                screen.info = "Hai già pescato dal mazzo: non puoi raccogliere dal pozzo!"
                self.layout_pit()
                self.flag = 0
                return
            if DEBUG:
                print('Picked up from pit', card)
            self.draw_source = 'pit'
            self.drawn_count += 1
            PLAYERINSTANCE['Local'].addcard(card)  # aggiunge al giocatore
            self.currentDeck.pick_fromtable(card)  # toglie dal pozzo
            self.numDiscarded -= 1
            self.flag = 1
            instance.condition = ''
            self.layout_pit()
            screen.info = "Hai raccolto %d carta/e dal pozzo. Puoi prenderne altre o scartare." % self.drawn_count
            # animazione
            anim = Animation(x=300, y=50, rotation=0, scale=1, t='out_back')
            anim.start(instance)
            if GAMEMODE == "Client":
                # inform server
                self.climsg_send("PICKPIT " + card)
            if GAMEMODE == "Server":
                # inform clients
                self.srvmsg_send("PICKPIT", card)

        if instance != self.oldinstance:
            self.flag = 0

        self.oldinstance = instance

    def callback_touch(self, instance, touch):
        '''se la carta e toccata'''
        if instance.collide_point(*touch.pos):
            instance._drag_origin = tuple(instance.pos)
            self.flag = 0
        if touch.is_double_tap:
            if DEBUG:
                print('Double tap')
            self.unselectall()
            return False

    def check_if_valid(self, cards):
        '''controlla se la calata di carte e valida'''
        if not cards:
            return 0
        work = list(cards)
        valid = 0
        rightorder = "123456789101112131"
        leftorder = "113121110987654321"
        tcards = ""
        pcards = []
        deleted = None
        if DEBUG:
            print("Checking", work)
        number = work[0][:-2]
        seed = work[0][:-1][-1]
        # work around for joker last in the list
        if work[-1].startswith('j'):
            deleted = work.pop()
            if DEBUG:
                print("last is joker, working around....")

        # check for same number
        for card in work:
            pcards.append(card[:-1])

            if (not card.startswith('j')) and card[:-2] != number:
                valid = 0
                break
            else:
                valid = 1
                if deleted:
                    work.append(deleted)  # put back joker
                    deleted = None

        if deleted:
            work.append(deleted)

        if len(pcards) != len(set(pcards)):  # duplicate same number and same seed
            if DEBUG:
                print('Duplicate found')
            valid = 0

        if valid == 1:
            if DEBUG:
                print('Same number')
            return valid

        # check for same seed
        oldcard = "100"
        for card in work:
            replacement = "." * len(str(oldcard[:-2]))
            if oldcard[:-2] == '9':  # caso del jolly tra 9 e 11
                replacement = replacement + "."

            if (card[:-1][-1] == seed) or card.startswith('j'):
                tcards = tcards + str(card[:-2])
                tcards = tcards.replace('j', replacement)
            else:
                valid = 0
                return valid
            oldcard = card
        if DEBUG:
            print('Same seed')
            print(tcards)

        m = re.search(tcards, rightorder)
        if m and m.group(0):
            valid = 1
            if DEBUG:
                print("RE says it's valid!", m.group(0))

        m = re.search(tcards, leftorder)
        if m and m.group(0):
            valid = 1
            if DEBUG:
                print("RE says it's valid!", m.group(0))

        return valid

    def unselectall(self):
        sm.get_screen('pinnacolabackground').info = ""
        for child in sm.get_screen('pinnacolabackground').children:
            if hasattr(child, 'card') and child.card in self.selcards:
                child.c = 1  # make border white
        self.selcards = []
        if DEBUG:
            print('Unselected')

    def on_selected(self, *args):
        if DEBUG:
            print('selected', args)

    def animation(self, i, screen='pinnacolabackground'):
        '''create animation for every card going on table'''
        for child in sm.get_screen(screen).children:
            if getattr(child, 'card', None) == i:
                # unbind callback_pos to avoid selection
                # when moving because of the animation
                child.unbind(pos=self.callback_pos)
                anim = Animation(scale=0.6, t='out_back')
                anim.start(child)
                child.do_translation = False

    def destroy(self, card):
        root = sm.get_screen('pinnacolabackground')
        for child in list(root.children):
            if getattr(child, 'card', None) == card:
                anim = Animation(scale=1, t='out_back')
                anim.start(child)
                root.remove_widget(child)
                break

############### Server side routines #####################################
    def msg_sendontable(self, stat):
        '''inform clients which card is DISCARDED'''
        self.srvmsg_send("DISCARDED", stat)

    def msg_pickedfromtable(self, stat):
        # inform clients PICKED UP
        self.srvmsg_send("PICKED UP", stat)

    def srvmsg_dropped(self, cards):
        line = ""
        for card in cards:
            line += str(card) + "-"
        line = line + str(PLAYERINSTANCE['Local'].left) + "-" + self.playername
        self.srvmsg_send("DROPPED", line)

    def srvmsg_send(self, header, msg):
        '''Server sends message msg to all clients.
            header is kind of message.
        '''
        payload = "%s %s" % (header, msg)
        for n in list(NAMES):
            conn = CONNECTION.get(n)
            if conn:
                conn.send_text(payload)

    def handle_CHAT(self, cla, message):
        if DEBUG:
            print("<%s> %s" % (cla.name, message))

        if message == "PICKDECK":
            conn = CONNECTION.get(cla.name)
            if conn:
                conn.send_text('<DECK>' + str(self.currentDeck.pickacard()))
            return

        self.relay_message(cla.name, message)  # relay messages to other players

        if message.startswith("PICKPIT "):
            if DEBUG:
                print("Doing pickpit things...")
            card = message[8:].strip()
            self.currentDeck.pick_fromtable(card)  # toglie dal pozzo
            self.numDiscarded -= 1
            self.destroy(card)
            self.layout_pit()

        elif message.startswith("DISCARDED "):
            self.numDiscarded += 1
            card = message[10:].strip()
            self.currentDeck.put_ontable(card)
            self.show_pit(card, sm.get_screen('pinnacolabackground'))

        elif message.startswith("DROPPED "):
            # receive cards dropped and nr cards left in hand
            cards = message[8:].split('-')
            if DEBUG:
                print("DROPPED %s", cards)
            if len(cards) >= 2:
                self.syncplayer(cla.name, cards[:-1], int(cards[-1]))

    def relay_message(self, sender, msg):
        '''broadcast messages to all clients except the original sender'''
        other = list(NAMES)
        if sender in other:
            other.remove(sender)
        payload = "%s-%s" % (msg, sender)
        for n in other:
            conn = CONNECTION.get(n)
            if conn:
                conn.send_text(payload)

############### Client side routines ###################################
    def connect_to_server(self):
        if SERVER:
            reactor.connectTCP(SERVER, PORT, EchoFactory(self))

    def on_connection(self, connection):
        '''runs only once when connection with server is successful'''
        if DEBUG:
            print("connected successfully with server!")
        sm.get_screen('intro').info = "Connected with server!"
        self.connection = connection
        # after connection wait message <INIT> then continue to play

    def climsg_dropped(self, cards):
        line = ""
        for card in cards:
            line += str(card) + "-"
        line = line + str(PLAYERINSTANCE['Local'].left)  # nr cards remained
        self.climsg_send("DROPPED " + line)

    def climsg_sendontable(self, card):
        self.climsg_send("DISCARDED " + card)

    def climsg_pickpit(self, card):
        self.climsg_send("PICKPIT " + card)

    def climsg_pickacard(self):
        '''send a message to server asking a card from deck'''
        self.climsg_send("PICKDECK")

    def climsg_send(self, msg):
        '''In client mode send message to connected Server'''
        if msg and self.connection:
            self.connection.send_text(msg)
        else:
            print('Server not found')

    def handle_message(self, msg):
        '''Handle (decode) messages/requests from server.
            <xxx> are answers to client questions
            xxx are spontaneous messages from server
        '''
        global PLAYERINSTANCE, NAMES
        if DEBUG:
            print("Message from server: %s" % msg)

        if "Welcome" in msg:
            self.climsg_send(self.playername)
        elif "exceeded" in msg:
            if DEBUG:
                print("not accepted, too many clients")
            sm.get_screen('intro').info = "Too many clients!!"
        elif "taken" in msg:
            if DEBUG:
                print("not accepted, id exists")
            sm.get_screen('intro').info = "Id taken already, change and try again."
        elif msg.startswith("<INIT>"):
            cards = msg[6:].split('-')
            self.cards_server = cards[:-1]
            gamersname = cards[-1].split('#')
            self.servername = gamersname[0].rstrip()
            # exclude the last name because it is the local player;
            # NAMES stores only the other players names without the server's name
            NAMES = gamersname[1:-2]

            if DEBUG:
                print("Getting cards from server %s" % self.servername)
                print("Players: %s %s" % (self.servername, NAMES))

            # create a new instance for server player
            if self.servername not in PLAYERINSTANCE:
                PLAYERINSTANCE[self.servername] = Player(self.servername)

            # and a new instance for all previously connected players
            for na in NAMES:
                if na not in PLAYERINSTANCE:
                    PLAYERINSTANCE[na] = Player(na)

            # now can continue to play after <INIT> is received
            self.startplay(sm.get_screen('pinnacolabackground'))

        elif msg.startswith("DISCARDED "):
            self.numDiscarded += 1
            if "-" in msg:
                msg = msg.split('-', 1)[0]
            card = msg[10:].strip()
            if self.currentDeck is not None:
                self.currentDeck.put_ontable(card)
            self.show_pit(card, sm.get_screen('pinnacolabackground'))
        elif msg.startswith("<DECK>"):
            card = msg[6:].strip()
            screen = sm.get_screen('pinnacolabackground')
            if card != "":
                self.draw_source = 'deck'
                self.drawn_count = 1
                PLAYERINSTANCE['Local'].addcard(card)
                screen.info = "Hai pescato dal mazzo. Ora puoi calare o scartare una carta."
                self.putonscreen(card)
            else:
                self.draw_source = None
                self.drawn_count = 0
                screen.info = "No more cards."
        elif msg.startswith("PICKPIT "):
            # if the message is relayed from server strip the original sender off
            if "-" in msg:
                msg = msg.split('-', 1)[0]
            self.numDiscarded -= 1
            card = msg[8:].strip()
            if self.currentDeck is not None:
                self.currentDeck.pick_fromtable(card)
            self.destroy(card)
            self.layout_pit()
        elif msg.startswith("DROPPED "):
            campi = msg[8:].split('-')
            if len(campi) >= 3:
                inhand = campi[-2]
                cards = campi[:-2]
                name = campi[-1].strip()
                if DEBUG:
                    print("<" + name + ">", "DROPPED", cards, "left in hand", inhand)
                self.syncplayer(name, cards, inhand)
        elif msg.startswith("NEWGAMER "):
            name = msg[9:].strip()
            # create new player instance
            if name not in PLAYERINSTANCE:
                PLAYERINSTANCE[name] = Player(name)
                NAMES.append(name)

    def syncplayer(self, name, cards='', inhand=''):
        '''synchronize data on players screens'''
        global PLAYERINSTANCE
        if name not in PLAYERINSTANCE:
            if DEBUG:
                print("Unknown player %s in syncplayer" % name)
            return
        player = PLAYERINSTANCE[name]
        if DEBUG:
            print("Screen %s assigned to %s player" % (player.screen, name))

        player.putdown(cards)
        player._nr = int(inhand)
        x = player.positions[player.pos % len(player.positions)]
        if not hasattr(player, 'group_x'):
            player.group_x = []
        player.group_x.append(x)
        player.pos += 1
        if DEBUG:
            print("X:", x)
        for i, card in enumerate(cards, start=1):
            self.putonscreen(card, player.screen, 100, 100, x, 180 - (20 * i), bind_pos=False)
            self.animation(card, player.screen)
        scr = sm.get_screen(player.screen)
        scr.points = player.points

    def status(self):
        '''Print on console local players' data'''
        print("Local player")
        print(" : selected", self.selcards)
        print(" : on hand ", PLAYERINSTANCE['Local'].hand)
        print(" : down    ", PLAYERINSTANCE['Local'].down)
        print(" : points  ", PLAYERINSTANCE['Local'].points)
        print(" : nr cards", PLAYERINSTANCE['Local'].left)
        if self.currentDeck is not None:
            print(" : pit     ", self.currentDeck.ontable)
        for n in NAMES:
            print(" Player <%s>" % n)
            print(" : on hand ", PLAYERINSTANCE[n].hand)
            print(" : down    ", PLAYERINSTANCE[n].down)
            print(" : points  ", PLAYERINSTANCE[n].points)
            print(" : nr cards", PLAYERINSTANCE[n].left)
        if self.cpu_active and self.cpu_name in PLAYERINSTANCE:
            cpu = PLAYERINSTANCE[self.cpu_name]
            print(" Player <%s> (CPU)" % self.cpu_name)
            print(" : on hand ", cpu.hand)
            print(" : down    ", cpu.down)
            print(" : points  ", cpu.points)
            print(" : nr cards", cpu.left)


class Info(Label):
    '''put some info on screen'''
    def __init__(self, root):
        self.layout = AnchorLayout(anchor_x='center', anchor_y='center')
        self.infotext = Label(text='Your turn, pick a card from Deck or Pit.')
        self.layout.add_widget(self.infotext)
        root.add_widget(self.layout)

    def showinfo(self, txt):
        self.layout.remove_widget(self.infotext)
        self.infotext = Label(text=txt)
        self.layout.add_widget(self.infotext)


################### Twisted Server implementation ######################
class Chat(LineReceiver):
    def __init__(self, users, app):
        self.users = users
        self.name = None
        self.state = "GETNAME"
        self.app = app

    def send_text(self, text):
        self.sendLine(str(text).encode('utf-8'))

    def connectionMade(self):
        self.send_text("Welcome to Pinnacola server. Set your id:")

    def connectionLost(self, reason):
        print("Connection lost with %s" % (self.name,))
        was_connected = self.name in NAMES
        if self.name in self.users:
            del self.users[self.name]
        if self.name in NAMES:
            NAMES.remove(self.name)
        CONNECTION.pop(self.name, None)
        if (
            was_connected
            and GAMEMODE == "Server"
            and not CONNECTION
            and self.app.currentDeck is not None
            and not self.app.cpu_active
        ):
            self.app.setup_cpu_player()

    def pushMessage(self, msg):
        self.send_text(msg)

    def lineReceived(self, line):
        text = line.decode('utf-8', errors='replace').strip()
        if self.state == "GETNAME":
            if DEBUG:
                print("New client request:", text)
            self.handle_GETNAME(text)
        else:
            self.app.handle_CHAT(self, text)

    def handle_GETNAME(self, name):
        global CONNECTION, NAMES, DECKINSTANCE, max_cards, PLAYERINSTANCE

        def relay_name(dt, instance=self):
            # send gamer names to everyone else
            tmp = list(NAMES)
            if self.name in tmp:
                tmp.remove(self.name)
            newgamer = NAMES[-1] if NAMES else ''
            if DEBUG:
                print("Gamers: %s" % NAMES)
                print("Newgamer: %s" % newgamer)
            for n in tmp:
                conn = CONNECTION.get(n)
                if conn:
                    conn.send_text('NEWGAMER %s' % newgamer)

        def delayed(dt, instance=self):
            if DECKINSTANCE and DECKINSTANCE.pit():
                instance.send_text("DISCARDED " + str(DECKINSTANCE.pit()[0]))

        if DEBUG:
            print("Connected users:", self.users)

        if not name:
            self.send_text("ID taken, please choose another.")
            return
        if name in NAMES or name == PLAYERINSTANCE['Local'].name:
            self.send_text("ID taken, please choose another.")
            return
        if len(NAMES) >= 3:
            self.send_text("Maximum clients number exceeded!")
            self.transport.loseConnection()
            return

        if DEBUG:
            print("Client %s accepted" % name)
        self.app.disable_cpu_player()
        sm.get_screen('intro').info = "Client %s accepted" % name
        self.name = name
        self.users[name] = self
        self.state = "CHAT"
        CONNECTION[name] = self  # link chat instances to global variable to be used outside
        NAMES.append(name)
        PLAYERINSTANCE[name] = Player(name)  # create new player instance (server side)

        message = ""
        for _ in range(max_cards):
            message = message + str(DECKINSTANCE.pickacard()) + "-"
        gamersname = "#"
        for n in NAMES:
            gamersname = gamersname + str(n) + "#"
        # send init message with cards in hand, name of the server and other players
        self.send_text('<INIT>' + message + str(PLAYERINSTANCE['Local'].name) + gamersname)
        # delay 1 sec
        Clock.schedule_once(relay_name, 1)
        # delay 2 sec
        Clock.schedule_once(delayed, 2)


class ChatFactory(Factory):
    def __init__(self, app):
        self.users = {}  # maps user names to Chat instances
        self.app = app

    def buildProtocol(self, addr):
        return Chat(self.users, self.app)


#################### Twisted Client implementation ########################
class EchoClient(LineReceiver):
    def send_text(self, text):
        self.sendLine(str(text).encode('utf-8'))

    def connectionMade(self):
        # link to routines inside the main app
        self.factory.app.on_connection(self)

    def lineReceived(self, line):
        # link to routines inside the main app
        msg = line.decode('utf-8', errors='replace')
        self.factory.app.handle_message(msg)


class EchoFactory(ClientFactory):
    protocol = EchoClient

    def __init__(self, app):
        self.app = app

    def clientConnectionLost(self, conn, reason):
        self.app.connection = None
        self.app.handle_message("connection lost")

    def clientConnectionFailed(self, conn, reason):
        self.app.connection = None
        self.app.handle_message("connection failed")
        sm.get_screen('intro').info = "Server not found!!"


if __name__ == '__main__':
    # Parsing command line flags
    # (to pass arguments to app use: python3 main.py -- -C
    # inline flag overrides ini file)
    arguments = sys.argv
    if "-C" in arguments:
        GAMEMODE = "Client"
    elif "-S" in arguments:
        GAMEMODE = "Server"
    # Create the screen manager
    sm = ScreenManager()
    sm.add_widget(IntroScreen(name='intro'))
    sm.add_widget(RulesScreen(name='rules'))
    sm.add_widget(SettingsScreen(name='settings'))
    sm.add_widget(PinnacolaBackground(name='pinnacolabackground'))
    sm.add_widget(Player2Screen(name='player2'))
    sm.add_widget(Player3Screen(name='player3'))
    sm.add_widget(Player4Screen(name='player4'))
    # put some info about gamemode on intro screen
    sm.get_screen('intro').info = " %s mode: connecting" % GAMEMODE
    # run application
    if DEBUG:
        print("About to run game....")
    PinnacolaApp().run()
