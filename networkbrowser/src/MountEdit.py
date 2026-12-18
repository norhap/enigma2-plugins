# for localized messages
from __future__ import print_function
from .__init__ import _
from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Components.ActionMap import ActionMap
from Components.Sources.Boolean import Boolean
from Components.Sources.StaticText import StaticText
from Components.config import config, ConfigIP, NoSave, ConfigText, ConfigEnableDisable, ConfigPassword, ConfigSelection, getConfigListEntry, ConfigYesNo
from Components.ConfigList import ConfigListScreen
from Components.Pixmap import Pixmap
from Components.ActionMap import ActionMap, NumberActionMap
from enigma import ePoint, eTimer
from Components.Console import Console
from Components.Harddisk import harddiskmanager
from .AutoMount import iAutoMount, AutoMount, mountedFilesystemDetails
import os
from re import sub as re_sub

from boxbranding import getImageDistro


class AutoMountEdit(Screen, ConfigListScreen):
	skin = """
		<screen name="AutoMountEdit" position="center,center" size="560,450" title="MountEdit">
			<ePixmap pixmap="skin_default/buttons/red.png" position="0,0" size="140,40" alphaTest="on" />
			<widget source="key_red" render="Label" position="0,0" zPosition="1" size="140,40" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" backgroundColor="#9f1313" transparent="1" />
			<widget name="config" position="5,50" size="550,250" zPosition="1" scrollbarMode="showOnDemand" />
			<ePixmap pixmap="skin_default/div-h.png" position="0,420" zPosition="1" size="560,2" />
			<widget source="introduction" render="Label" position="10,430" size="540,21" zPosition="10" font="Regular;21" horizontalAlignment="center" verticalAlignment="center" backgroundColor="#25062748" transparent="1"/>
			<widget source="VKeyIcon" render="Pixmap" pixmap="skin_default/buttons/key_text.png" position="10,430" zPosition="10" size="35,25" transparent="1" alphaTest="on">
				<convert type="ConditionalShowHide" />
			</widget>
			<widget name="HelpWindow" pixmap="skin_default/vkey_icon.png" position="160,350" zPosition="1" size="1,1" transparent="1" alphaTest="on" />
		</screen>"""

	def __init__(self, session, plugin_path, mountinfo=None, newmount=True):
		self.skin_path = plugin_path
		self.session = session
		Screen.__init__(self, self.session)

		self.onChangedEntry = []
		self.mountinfo = mountinfo
		self.newmount = newmount
		if self.mountinfo is None:
			#Initialize blank mount enty
			self.mountinfo = {'isMounted': False, 'mountusing': False, 'active': False, 'ip': False, 'sharename': False, 'sharedir': False, 'username': False, 'password': False, 'mounttype': False, 'options': False, 'hdd_replacement': False}

		self.applyConfigRef = None
		self.updateConfigRef = None
		self.mounts = iAutoMount.getMountsList()
		self.createConfig()

		self["actions"] = NumberActionMap(["ColorActions", "OkCancelActions"],
		{
			"cancel": self.close,
			"red": self.close,
			"ok": self.ok,
			"green": self.ok,
		}, -2)

		self["VirtualKB"] = ActionMap(["VirtualKeyboardActions"],
		{
			"showVirtualKeyboard": self.KeyText,
		}, -2)

		self.list = []
		ConfigListScreen.__init__(self, self.list, session=self.session)
		self.createSetup()
		self.onLayoutFinish.append(self.layoutFinished)
		# Initialize Buttons
		self["VKeyIcon"] = Boolean(False)
		self["HelpWindow"] = Pixmap()
		self["introduction"] = StaticText(_("Press OK to activate the settings."))
		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("Save"))
		self.selectionChanged()

	# for summary:
	def changedEntry(self):
		for x in self.onChangedEntry:
			x()

	def getCurrentEntry(self):
		return self["config"].getCurrent()[0]

	def getCurrentValue(self):
		return str(self["config"].getCurrent()[1].getText())

	def createSummary(self):
		from Screens.Setup import SetupSummary
		return SetupSummary

	def layoutFinished(self):
		self.setup_title = _("Mounts editor")
		Screen.setTitle(self, _(self.setup_title))
		self["VKeyIcon"].boolean = False
		self["VirtualKB"].setEnabled(False)
		self["HelpWindow"].hide()

	# helper function to convert ips from a sring to a list of ints
	def convertIP(self, ip):
		strIP = ip.split('.')
		ip = []
		for x in strIP:
			ip.append(int(x))
		return ip

	def exit(self):
		self.close()

	def createConfig(self):
		self.mountusingEntry = None
		self.sharenameEntry = None
		self.mounttypeEntry = None
		self.activeEntry = None
		self.ipEntry = None
		self.sharedirEntry = None
		self.optionsEntry = None
		self.usernameEntry = None
		self.passwordEntry = None
		self.hdd_replacementEntry = None

		self.mountusing = []
		self.mountusing.append(("autofs", _("AUTOFS (mount as needed)")))
		self.mountusing.append(("fstab", _("FSTAB (mount at boot)")))
		self.mountusing.append(("enigma2", _("Enigma2 (mount using enigma2)")))
		self.mountusing.append(("old_enigma2", _("Enigma2 old format (mount using linux)")))

		self.sharetypelist = []
		self.sharetypelist.append(("cifs", _("CIFS share")))
		self.sharetypelist.append(("nfs", _("NFS share")))

		mountusing_default = "fstab"
		if getImageDistro() in ("openvix", "easy-gui-aus", "beyonwiz", "openatv", "openhdf"):
			mountusing_default = "autofs"

		if 'mountusing' in self.mountinfo:
			mountusing = self.mountinfo['mountusing']
			if mountusing is False:
				mountusing = mountusing_default
		else:
				mountusing = mountusing_default

		if 'mounttype' in self.mountinfo:
			mounttype = self.mountinfo['mounttype']
			if mounttype is False:
				mounttype = "nfs"
		else:
			mounttype = "nfs"

		if 'active' in self.mountinfo:
			active = self.mountinfo['active']
			if active == 'True':
				active = True
			if active == 'False':
				active = False
		else:
			active = True
		if 'ip' in self.mountinfo:
			if self.mountinfo['ip'] is False:
				ip = [192, 168, 0, 0]
			else:
				ip = self.convertIP(self.mountinfo['ip'])
		else:
			ip = [192, 168, 0, 0]

		if mounttype == "nfs":
			defaultOptions = "rw,nolock,tcp"
		else:
			defaultOptions = "rw,utf8,vers=2.0"
		if self.mountinfo['sharename'] and 'sharename' in self.mountinfo:
			sharename = re_sub(r"\W", "", self.mountinfo['sharename'])
			self.old_sharename = sharename
		else:
			sharename = ""
			self.old_sharename = None
		if 'sharedir' in self.mountinfo:
			sharedir = self.mountinfo['sharedir']
			self.old_sharedir = sharedir
		else:
			sharedir = ""
			self.old_sharedir = None
		if 'options' in self.mountinfo:
			options = self.mountinfo['options']
		else:
			options = defaultOptions
		if 'username' in self.mountinfo:
			username = self.mountinfo['username']
		else:
			username = ""
		if 'password' in self.mountinfo:
			password = self.mountinfo['password']
		else:
			password = ""
		if 'hdd_replacement' in self.mountinfo:
			hdd_replacement = self.mountinfo['hdd_replacement']
			if hdd_replacement == 'True':
				hdd_replacement = True
			if hdd_replacement == 'False':
				hdd_replacement = False
		else:
			hdd_replacement = False
		if sharename is False:
			sharename = ""
		if sharedir is False:
			sharedir = ""
		if username is False:
			username = ""
		if password is False:
			password = ""

		self.mountusingConfigEntry = NoSave(ConfigSelection(self.mountusing, default=mountusing))
		self.activeConfigEntry = NoSave(ConfigEnableDisable(default=active))
		self.ipConfigEntry = NoSave(ConfigIP(default=ip))
		self.sharenameConfigEntry = NoSave(ConfigText(default=sharename, visible_width=50, fixed_size=False))
		self.sharedirConfigEntry = NoSave(ConfigText(default=sharedir, visible_width=50, fixed_size=False))
		self.optionsConfigEntry = NoSave(ConfigText(default=defaultOptions, visible_width=50, fixed_size=False))
		if options is not False:
			self.optionsConfigEntry.value = options
		self.usernameConfigEntry = NoSave(ConfigText(default=username, visible_width=50, fixed_size=False))
		self.passwordConfigEntry = NoSave(ConfigPassword(default=password, visible_width=50, fixed_size=False))
		self.mounttypeConfigEntry = NoSave(ConfigSelection(self.sharetypelist, default=mounttype))
		self.hdd_replacementConfigEntry = NoSave(ConfigYesNo(default=hdd_replacement))

	def createSetup(self):
		self.list = []
		self.mountusingEntry = getConfigListEntry(_("Mount using"), self.mountusingConfigEntry)
		self.list.append(self.mountusingEntry)
		self.activeEntry = getConfigListEntry(_("Active"), self.activeConfigEntry)
		self.list.append(self.activeEntry)
		self.sharenameEntry = getConfigListEntry(_("Local share name"), self.sharenameConfigEntry)
		self.list.append(self.sharenameEntry)
		self.mounttypeEntry = getConfigListEntry(_("Mount type"), self.mounttypeConfigEntry)
		self.list.append(self.mounttypeEntry)
		self.ipEntry = getConfigListEntry(_("Server IP"), self.ipConfigEntry)
		self.list.append(self.ipEntry)
		self.sharedirEntry = getConfigListEntry(_("Server share"), self.sharedirConfigEntry)
		self.list.append(self.sharedirEntry)
		self.hdd_replacementEntry = getConfigListEntry(_("Use as HDD replacement"), self.hdd_replacementConfigEntry)
		self.list.append(self.hdd_replacementEntry)
		self.optionsEntry = getConfigListEntry(_("Mount options"), self.optionsConfigEntry)
		self.list.append(self.optionsEntry)
		if self.mounttypeConfigEntry.value == "cifs":
			self.usernameEntry = getConfigListEntry(_("Username"), self.usernameConfigEntry)
			self.list.append(self.usernameEntry)
			self.passwordEntry = getConfigListEntry(_("Password"), self.passwordConfigEntry)
			self.list.append(self.passwordEntry)

		self["config"].list = self.list
		self["config"].l.setList(self.list)
		self["config"].onSelectionChanged.append(self.selectionChanged)

	def newConfig(self):
		if self["config"].getCurrent() == self.mounttypeEntry:
			if self.mounttypeConfigEntry.value == "nfs":
				defaultOptions = "rw,nolock,tcp"
			else:
				defaultOptions = "rw,utf8,vers=2.0"
			if 'options' in self.mountinfo:
				options = self.mountinfo['options']
			else:
				options = defaultOptions
			self.optionsConfigEntry = NoSave(ConfigText(default=defaultOptions, visible_width=50, fixed_size=False))
			if options is not False:
				self.optionsConfigEntry.value = options
			self.createSetup()

	def KeyText(self):
		print("Green Pressed")
		if self["config"].getCurrent() == self.sharenameEntry:
			self.session.openWithCallback(lambda x: self.VirtualKeyBoardCallback(x, 'sharename'), VirtualKeyBoard, title=(_("Enter share name:")), text=self.sharenameConfigEntry.value)
		if self["config"].getCurrent() == self.sharedirEntry:
			self.session.openWithCallback(lambda x: self.VirtualKeyBoardCallback(x, 'sharedir'), VirtualKeyBoard, title=(_("Enter share directory:")), text=self.sharedirConfigEntry.value)
		if self["config"].getCurrent() == self.optionsEntry:
			self.session.openWithCallback(lambda x: self.VirtualKeyBoardCallback(x, 'options'), VirtualKeyBoard, title=(_("Enter options:")), text=self.optionsConfigEntry.value)
		if self["config"].getCurrent() == self.usernameEntry:
			self.session.openWithCallback(lambda x: self.VirtualKeyBoardCallback(x, 'username'), VirtualKeyBoard, title=(_("Enter username:")), text=self.usernameConfigEntry.value)
		if self["config"].getCurrent() == self.passwordEntry:
			self.session.openWithCallback(lambda x: self.VirtualKeyBoardCallback(x, 'password'), VirtualKeyBoard, title=(_("Enter password:")), text=self.passwordConfigEntry.value)

	def VirtualKeyBoardCallback(self, callback=None, entry=None):
		if callback is not None and len(callback) and entry is not None and len(entry):
			if entry == 'sharename':
				self.sharenameConfigEntry.setValue(callback)
				self["config"].invalidate(self.sharenameConfigEntry)
			if entry == 'sharedir':
				self.sharedirConfigEntry.setValue(callback)
				self["config"].invalidate(self.sharedirConfigEntry)
			if entry == 'options':
				self.optionsConfigEntry.setValue(callback)
				self["config"].invalidate(self.optionsConfigEntry)
			if entry == 'username':
				self.usernameConfigEntry.setValue(callback)
				self["config"].invalidate(self.usernameConfigEntry)
			if entry == 'password':
				self.passwordConfigEntry.setValue(callback)
				self["config"].invalidate(self.passwordConfigEntry)

	def keyLeft(self):
		ConfigListScreen.keyLeft(self)
		self.newConfig()

	def keyRight(self):
		ConfigListScreen.keyRight(self)
		self.newConfig()

	def selectionChanged(self):
		current = self["config"].getCurrent()
		if current == self.mountusingEntry or current == self.activeEntry or current == self.ipEntry or current == self.mounttypeEntry or current == self.hdd_replacementEntry:
			self["VKeyIcon"].boolean = False
			self["VirtualKB"].setEnabled(False)
		else:
			helpwindowpos = self["HelpWindow"].getPosition()
			if current[1].help_window.instance is not None:
				current[1].help_window.instance.move(ePoint(helpwindowpos[0], helpwindowpos[1]))
				self["VKeyIcon"].boolean = True
				self["VirtualKB"].setEnabled(True)

	def ok(self):
		current = self["config"].getCurrent()
		if current == self.sharenameEntry or current == self.sharedirEntry or current == self.sharedirEntry or current == self.optionsEntry or current == self.usernameEntry or current == self.passwordEntry:
			if current[1].help_window.instance is not None:
				current[1].help_window.instance.hide()

		sharename = re_sub(r"\W", "", self.sharenameConfigEntry.value)
		if self.sharedirConfigEntry.value.startswith("/"):
			sharedir = self.sharedirConfigEntry.value[1:]
		else:
			sharedir = self.sharedirConfigEntry.value

		sharexists = False
		for data in self.mounts:
			if self.mounts[data]['sharename'] == self.old_sharename:
				sharexists = True
				break

		if not self.newmount and self.old_sharename and self.old_sharename != self.sharenameConfigEntry.value:
			self.session.openWithCallback(self.updateConfig, MessageBox, _("You have changed the share name!\nUpdate existing entry and continue?\n"), default=False)
		elif not self.newmount and self.old_sharename and self.old_sharename == self.sharenameConfigEntry.value and sharexists:
			self.session.openWithCallback(self.updateConfig, MessageBox, _("A mount entry with this name already exists!\nUpdate existing entry and continue?\n"), default=False)
		else:
			self.session.openWithCallback(self.applyConfig, MessageBox, _("Are you sure you want to save this network mount?\n\n"))

	def updateConfig(self, ret=False):
		if (ret == True):
			self.updateError = None
			self.updateConfigRef = self.session.openWithCallback(self.updateConfigfinishedCB, MessageBox, _("Please wait while updating your network mount..."), type=MessageBox.TYPE_INFO, enable_input=False)
			old = iAutoMount.automounts[self.old_sharename]
			if old["mountusing"] == "fstab" and self.mountusingConfigEntry.value == "autofs":
				self.prepareFstabToAutofs(old)
			else:
				self.updateConfigApply()
		else:
			self.close()

	def prepareFstabToAutofs(self, old):
		if old["hdd_replacement"] in ("True", True):
			self.updateError = _("Changing an HDD replacement from FSTAB to AUTOFS is not supported automatically.")
			self.updateConfigRef.close(False)
			return
		if (old["mounttype"] != self.mounttypeConfigEntry.value
				or old["ip"] != self.ipConfigEntry.getText()
				or old["sharedir"].lstrip("/") != self.sharedirConfigEntry.value.lstrip("/")
				or old["sharename"] != self.sharenameConfigEntry.value
				or self.hdd_replacementConfigEntry.value):
			self.updateError = _("Change the mount mode and mount details in separate steps.")
			self.updateConfigRef.close(False)
			return
		path = os.path.join("/media/net", old["sharename"])
		source = (old["ip"] + ":/" + old["sharedir"]) if old["mounttype"] == "nfs" else ("//" + old["ip"] + "/" + old["sharedir"])
		try:
			with open("/etc/fstab") as fstab:
				for line in fstab:
					fields = line.split()
					if fields and not fields[0].startswith("#") and source in fields and (len(fields) < 2 or fields[0] != source or fields[1] != path):
						self.updateError = _("The previous share is also used by another FSTAB entry; the configuration was not changed.")
						self.updateConfigRef.close(False)
						return
			mounted = mountedFilesystemDetails().get(path)
		except OSError as err:
			print("[NetworkBrowser] Unable to check the previous mount: %s" % err)
			self.updateError = _("Unable to check the previous mount; the configuration was not changed.")
			self.updateConfigRef.close(False)
			return
		if mounted is None:
			harddiskmanager.removeMountedPartition(path)
			self.updateConfigApply()
			return
		if mounted[0] != source or mounted[1] not in ("nfs", "nfs4", "cifs", "smb3"):
			self.updateError = _("The previous mount point is occupied by a different filesystem; the configuration was not changed.")
			self.updateConfigRef.close(False)
			return
		self.previousMountPath = path
		self.transitionPending = True
		self.transitionConsole = Console()
		self.transitionTimer = eTimer()
		self.transitionTimer.callback.append(self.fstabTransitionTimeout)
		self.transitionTimer.startLongTimer(30)
		self.transitionConsole.ePopen(("umount", "umount", path), self.fstabTransitionFinished)

	def fstabTransitionTimeout(self):
		if self.transitionPending:
			self.transitionPending = False
			self.transitionConsole.killAll()
			self.updateError = _("The previous mount did not unmount in time. Check its state before retrying.")
			self.updateConfigRef.close(False)

	def fstabTransitionFinished(self, output, retval, extra_args):
		if not self.transitionPending:
			return
		self.transitionPending = False
		self.transitionTimer.stop()
		try:
			stillMounted = self.previousMountPath in mountedFilesystemDetails()
		except OSError as err:
			print("[NetworkBrowser] Unable to verify the previous mount: %s" % err)
			self.updateError = _("Unable to check the previous mount; the configuration was not changed.")
			self.updateConfigRef.close(False)
			return
		if retval or stillMounted:
			print("[NetworkBrowser] Unable to unmount previous mount %s (status %s)" % (self.previousMountPath, retval))
			self.updateError = _("The previous mount could not be unmounted. It may be in use; the configuration was not changed.")
			self.updateConfigRef.close(False)
			return
		harddiskmanager.removeMountedPartition(self.previousMountPath)
		self.updateConfigApply()

	def updateConfigApply(self):
		xml_sharename = self.old_sharename if self.old_sharename != self.sharenameConfigEntry.value else self.sharenameConfigEntry.value
		sharedir = self.sharedirConfigEntry.value
		if sharedir.startswith("/"):
			sharedir = sharedir[1:]
		iAutoMount.setMountsAttribute(xml_sharename, "mountusing", self.mountusingConfigEntry.value)
		iAutoMount.setMountsAttribute(xml_sharename, "sharename", self.sharenameConfigEntry.value)
		iAutoMount.setMountsAttribute(xml_sharename, "active", self.activeConfigEntry.value)
		iAutoMount.setMountsAttribute(xml_sharename, "ip", self.ipConfigEntry.getText())
		iAutoMount.setMountsAttribute(xml_sharename, "sharedir", sharedir)
		iAutoMount.setMountsAttribute(xml_sharename, "mounttype", self.mounttypeConfigEntry.value)
		iAutoMount.setMountsAttribute(xml_sharename, "options", self.optionsConfigEntry.value)
		iAutoMount.setMountsAttribute(xml_sharename, "username", self.usernameConfigEntry.value)
		iAutoMount.setMountsAttribute(xml_sharename, "password", self.passwordConfigEntry.value)
		iAutoMount.setMountsAttribute(xml_sharename, "hdd_replacement", self.hdd_replacementConfigEntry.value)
		iAutoMount.writeMountsConfig()
		iAutoMount.getAutoMountPoints(self.updateConfigDataAvail, True, self.sharenameConfigEntry.value)

	def updateConfigDataAvail(self, data):
		self.updateConfigRef.close(data)

	def updateConfigfinishedCB(self, data):
		if data is True:
			self.session.openWithCallback(self.Updatefinished, MessageBox, _("Your network mount has been updated."), type=MessageBox.TYPE_INFO, timeout=10)
		elif data is False:
			self.session.open(MessageBox, self.updateError or _("The network mount could not be updated."), type=MessageBox.TYPE_ERROR)

	def Updatefinished(self, data):
		if data is not None:
			if data is True:
				self.close()

	def applyConfig(self, ret=False):
		if (ret == True):
			data = {'isMounted': False, 'mountusing': False, 'active': False, 'ip': False, 'sharename': False, 'sharedir': False,
					'username': False, 'password': False, 'mounttype': False, 'options': False, 'hdd_replacement': False}
			data['mountusing'] = self.mountusingConfigEntry.value
			data['active'] = self.activeConfigEntry.value
			data['ip'] = self.ipConfigEntry.getText()
			data['sharename'] = re_sub(r"\W", "", self.sharenameConfigEntry.value)
			# "\W" matches everything that is "not numbers, letters, or underscores",where the alphabet defaults to ASCII.
			if self.sharedirConfigEntry.value.startswith("/"):
				data['sharedir'] = self.sharedirConfigEntry.value[1:]
			else:
				data['sharedir'] = self.sharedirConfigEntry.value
			data['options'] = self.optionsConfigEntry.value
			data['mounttype'] = self.mounttypeConfigEntry.value
			data['username'] = self.usernameConfigEntry.value
			data['password'] = self.passwordConfigEntry.value
			data['hdd_replacement'] = self.hdd_replacementConfigEntry.value
			self.applyConfigRef = None
			self.applyConfigRef = self.session.openWithCallback(self.applyConfigfinishedCB, MessageBox, _("Please wait for activation of your network mount..."), type=MessageBox.TYPE_INFO, enable_input=False)
			iAutoMount.automounts[self.sharenameConfigEntry.value] = data
			iAutoMount.writeMountsConfig()
			iAutoMount.getAutoMountPoints(self.applyConfigDataAvail, True, data['sharename'])
		else:
			self.close()

	def applyConfigDataAvail(self, data):
		self.applyConfigRef.close(data)

	def applyConfigfinishedCB(self, data):
		if data is True:
			self.session.openWithCallback(self.applyfinished, MessageBox, _("Your network mount has been activated."), type=MessageBox.TYPE_INFO, timeout=10)
		elif data is False:
			self.session.open(MessageBox, _("The network mount could not be activated."), type=MessageBox.TYPE_ERROR)

	def applyfinished(self, data):
		if data is not None:
			if data is True:
				self.close()
