# -*- coding: utf-8 -*-
# for localized messages
from .__init__ import _
from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Components.Sources.StaticText import StaticText
from Components.ActionMap import ActionMap
from Components.Console import Console
from Components.Network import iNetwork
from Components.Sources.List import List
from Tools.LoadPixmap import LoadPixmap
from Tools.Directories import resolveFilename, SCOPE_PLUGINS, SCOPE_SKINS, SCOPE_GUISKIN, fileExists
from enigma import eTimer
import os
from .AutoMount import iAutoMount, AutoMount, mountedFilesystems
from .MountEdit import AutoMountEdit


class AutoMountView(Screen):
	skin = """
		<screen name="AutoMountView" position="90,140" size="560,350" title="MountView">
			<ePixmap pixmap="skin_default/buttons/red.png" position="0,0" size="140,40" alphaTest="on" />
			<ePixmap pixmap="skin_default/buttons/yellow.png" position="280,0" size="140,40" alphaTest="on" />
			<widget source="key_red" render="Label" position="0,0" zPosition="1" size="140,40" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" backgroundColor="#9f1313" transparent="1" />
			<widget source="key_yellow" render="Label" position="280,0" zPosition="1" size="140,40" font="Regular;20" horizontalAlignment="center" verticalAlignment="center" backgroundColor="#a08500" transparent="1" />
			<widget source="legend1" render="Label" position="0,50" zPosition="1" size="130,40" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" backgroundColor="#25062748" transparent="1" />
			<widget source="legend2" render="Label" position="130,50" zPosition="1" size="310,40" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" backgroundColor="#25062748" transparent="1" />
			<widget source="legend3" render="Label" position="410,50" zPosition="1" size="100,40" font="Regular;18" horizontalAlignment="center" verticalAlignment="center" backgroundColor="#25062748" transparent="1" />
			<ePixmap pixmap="skin_default/div-h.png" position="0,90" zPosition="2" size="560,2" />
			<widget source="config" render="Listbox" position="5,100" size="555,200" scrollbarMode="showOnDemand">
				<convert type="TemplatedMultiContent">
					{"template": [
									MultiContentEntryPixmapAlphaTest(pos = (15, 1), size = (48, 48), png = 0), # index 0 is the isMounted pixmap
									MultiContentEntryText(pos = (100, 3), size = (200, 25), font=0, flags = RT_HALIGN_LEFT, text = 1), # index 1 is the sharename
									MultiContentEntryText(pos = (290, 5), size = (150, 17), font=1, flags = RT_HALIGN_LEFT, text = 2), # index 2 is the IPdescription
									MultiContentEntryText(pos = (100, 29), size = (350, 17), font=1, flags = RT_HALIGN_LEFT, text = 3), # index 3 is the DIRdescription
									MultiContentEntryPixmapAlphaTest(pos = (450, 9), size = (48, 48), png = 4), # index 4 is the activepng pixmap
									MultiContentEntryPixmapAlphaTest(pos = (480, 1), size = (48, 48), png = 5), # index 4 is the mounttype pixmap
							],
					"fonts": [gFont("Regular", 20),gFont("Regular", 14)],
					"itemHeight": 50
					}
				</convert>
			</widget>
			<ePixmap pixmap="skin_default/div-h.png" position="0,310" zPosition="1" size="560,2" />
			<widget source="introduction" render="Label" position="110,320" size="300,20" zPosition="10" font="Regular;21" horizontalAlignment="center" verticalAlignment="center" backgroundColor="#25062748" transparent="1" />
		</screen>"""

	def __init__(self, session, plugin_path):
		self.skin_path = plugin_path
		self.session = session
		Screen.__init__(self, session)
		Screen.setTitle(self, _("Mount Viewer"))
		self.mounts = None
		self.applyConfigRef = None
		self["actions"] = ActionMap(["OkCancelActions"],
		{
			"ok": self.keyOK,
			"cancel": self.exit,

		})
		self["shortcuts"] = ActionMap(["ShortcutActions"],
		{
			"red": self.exit,
			"yellow": self.delete,
		})
		self["legend1"] = StaticText(_("Mounted or\naccessible"))
		self["legend2"] = StaticText(_("Mount informations"))
		self["legend3"] = StaticText(_("Active/\nInactive"))
		self["introduction"] = StaticText(_("Press OK to edit the settings."))
		self["key_red"] = StaticText(_("Close"))
		self["key_yellow"] = StaticText(_("Delete mount"))

		self.onChangedEntry = []
		self.list = []
		self.autofsStatus = {}
		self.autofsPending = []
		self.autofsCheckId = 0
		self.autofsConsole = None
		self["config"] = List(self.list)
		self.showMountsList()
		self.mountStateTimer = eTimer()
		self.mountStateTimer.callback.append(self.refreshMountStates)
		self.autofsTimer = eTimer()
		self.autofsTimer.callback.append(self.autofsCheckTimeout)
		self.onShow.append(self.startMountChecks)
		self.onHide.append(self.stopMountChecks)
		self.onClose.append(self.stopMountChecks)

	def createSummary(self):
		from Screens.PluginBrowser import PluginBrowserSummary
		return PluginBrowserSummary

	def selectionChanged(self):
		if len(self.list) == 0:
			return
		self.sel = self['config'].getCurrent()
		if self.sel:
			try:
				name = str(self.sel[1])
				desc = str(self.sel[2].replace('IP: ', '')) + '/' + str(self.sel[3].replace('Dir: ', ''))
			except:
				name = ""
				desc = ""
		else:
			name = ""
			desc = ""
		for cb in self.onChangedEntry:
			cb(name, desc)

	def showMountsList(self):
		self.list = []
		self.mounts = iAutoMount.getMountsList()
		for sharename in list(self.mounts.keys()):
			mountentry = iAutoMount.automounts[sharename]
			self.list.append(self.buildMountViewItem(mountentry))
		self["config"].setList(self.list)
		self["config"].list.sort(key=lambda x: (x[6], x[1]))
		if self.selectionChanged not in self["config"].onSelectionChanged:
			self["config"].onSelectionChanged.append(self.selectionChanged)

	def startMountChecks(self):
		self.mounts = iAutoMount.getMountsList()
		self.autofsStatus = {}
		self.autofsPending = []
		self["introduction"].setText(_("AUTOFS: last access check. OK: edit."))
		for name, entry in self.mounts.items():
			if entry["mountusing"] == "autofs":
				self.autofsStatus[name] = None if entry["active"] in ("True", True) else False
				if entry["active"] in ("True", True):
					self.autofsPending.append(name)
		self.updateMountList()
		self.refreshMountStates()
		self.checkNextAutofs()

	def stopMountChecks(self):
		self.mountStateTimer.stop()
		self.autofsTimer.stop()
		self.autofsPending = []
		self.autofsCheckId += 1
		if self.autofsConsole:
			self.autofsConsole.killAll()
			self.autofsConsole = None

	def checkNextAutofs(self):
		if not self.autofsPending:
			return
		name = self.autofsPending.pop(0)
		if name in ("", ".", "..") or os.path.basename(name) != name:
			print("[NetworkBrowser] Invalid AUTOFS share name: %r" % name)
			self["introduction"].setText(_("An AUTOFS mount could not be checked."))
			self.checkNextAutofs()
			return
		self.autofsCheckId += 1
		checkId = self.autofsCheckId
		self.autofsConsole = Console()
		self.autofsTimer.startLongTimer(10)
		path = os.path.join("/media/autofs", name)
		self.autofsConsole.ePopen(("/bin/sh", "sh", "-c", 'cd "$1"', "autofs-check", path), self.autofsCheckFinished, (name, checkId))

	def autofsCheckFinished(self, output, retval, extra_args):
		name, checkId = extra_args
		if checkId != self.autofsCheckId:
			return
		self.autofsCheckId += 1
		self.autofsTimer.stop()
		self.autofsConsole = None
		if retval:
			print("[NetworkBrowser] AUTOFS access check failed for %s (status %s)" % (name, retval))
			self.autofsStatus[name] = False
		else:
			try:
				mounted = mountedFilesystems().get(os.path.join("/media/autofs", name))
				if mounted in ("nfs", "nfs4", "cifs", "smb3"):
					self.autofsStatus[name] = True
				else:
					print("[NetworkBrowser] AUTOFS access for %s did not produce a network mount" % name)
					self["introduction"].setText(_("An AUTOFS mount could not be checked."))
			except OSError as err:
				print("[NetworkBrowser] Unable to verify AUTOFS access: %s" % err)
				self["introduction"].setText(_("An AUTOFS mount could not be checked."))
		self.updateMountList()
		self.checkNextAutofs()

	def autofsCheckTimeout(self):
		self.autofsCheckId += 1
		print("[NetworkBrowser] AUTOFS access check timed out")
		self["introduction"].setText(_("An AUTOFS mount could not be checked."))
		if self.autofsConsole:
			self.autofsConsole.killAll()
			self.autofsConsole = None
		self.updateMountList()
		self.checkNextAutofs()

	def refreshMountStates(self):
		try:
			mounted = mountedFilesystems()
		except OSError as err:
			print("[NetworkBrowser] Unable to read mounted filesystems: %s" % err)
			self.session.open(MessageBox, _("Unable to check network mount status."), type=MessageBox.TYPE_ERROR)
			return
		changed = False
		for name, entry in self.mounts.items():
			if entry["mountusing"] == "autofs":
				continue
			if entry["hdd_replacement"] in ("True", True):
				path = "/media/hdd"
			else:
				path = "/media/net/" + name
			isMounted = mounted.get(path) in ("nfs", "nfs4", "cifs", "smb3")
			if entry["isMounted"] != isMounted:
				entry["isMounted"] = isMounted
				changed = True
		if changed:
			self.updateMountList()
		self.mountStateTimer.startLongTimer(2)

	def updateMountList(self):
		current = self["config"].getCurrent()
		currentName = current[1] if current else None
		self.list = [self.buildMountViewItem(entry) for entry in self.mounts.values()]
		self.list.sort(key=lambda item: (item[6], item[1]))
		self["config"].updateList(self.list)
		for index, item in enumerate(self.list):
			if item[1] == currentName:
				self["config"].index = index
				break

	def buildMountViewItem(self, entry):
		mode = 2
		mounted = self.autofsStatus.get(entry["sharename"]) if entry["mountusing"] == "autofs" else entry["isMounted"]
		if mounted is True:
			mode = 0
			if fileExists(resolveFilename(SCOPE_GUISKIN, "networkbrowser/ok.png")):
				isMountedpng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_GUISKIN, "networkbrowser/ok.png"))
			else:
				isMountedpng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_PLUGINS, "SystemPlugins/NetworkBrowser/icons/ok.png"))
		elif mounted is False:
			mode = 1
			if fileExists(resolveFilename(SCOPE_GUISKIN, "networkbrowser/cancel.png")):
				isMountedpng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_GUISKIN, "networkbrowser/cancel.png"))
			else:
				isMountedpng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_PLUGINS, "SystemPlugins/NetworkBrowser/icons/cancel.png"))
		else:
			isMountedpng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_PLUGINS, "SystemPlugins/NetworkBrowser/icons/update.png"))
		sharename = entry["sharename"]
		IPdescription = _("IP:") + " " + str(entry["ip"])
		DIRdescription = _("Dir:") + " " + str(entry["sharedir"])
		if entry["active"] == 'True' or entry["active"] == True:
			if fileExists(resolveFilename(SCOPE_GUISKIN, "icons/lock_on.png")):
				activepng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_GUISKIN, "icons/lock_on.png"))
			else:
				activepng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_SKINS, "skin_default/icons/lock_on.png"))
		if entry["active"] == 'False' or entry["active"] == False:
			if fileExists(resolveFilename(SCOPE_GUISKIN, "icons/lock_error.png")):
				activepng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_GUISKIN, "icons/lock_error.png"))
			else:
				activepng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_SKINS, "skin_default/icons/lock_error.png"))
		if entry["mounttype"] == 'nfs':
			if fileExists(resolveFilename(SCOPE_GUISKIN, "networkbrowser/i-nfs.png")):
				mounttypepng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_GUISKIN, "networkbrowser/i-nfs.png"))
			else:
				mounttypepng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_PLUGINS, "SystemPlugins/NetworkBrowser/icons/i-nfs.png"))
		if entry["mounttype"] == 'cifs':
			if fileExists(resolveFilename(SCOPE_GUISKIN, "networkbrowser/i-smb.png")):
				mounttypepng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_GUISKIN, "networkbrowser/i-smb.png"))
			else:
				mounttypepng = LoadPixmap(cached=True, path=resolveFilename(SCOPE_PLUGINS, "SystemPlugins/NetworkBrowser/icons/i-smb.png"))
		return ((isMountedpng, sharename, IPdescription, DIRdescription, activepng, mounttypepng, mode))

	def exit(self):
		self.close()

	def keyOK(self, returnValue=None):
		cur = self["config"].getCurrent()
		if cur:
			returnValue = cur[1]
			self.session.openWithCallback(self.MountEditClosed, AutoMountEdit, self.skin_path, iAutoMount.automounts[returnValue], False)

	def MountEditClosed(self, returnValue=None):
		if returnValue == None:
			self.showMountsList()

	def delete(self, returnValue=None):
		cur = self["config"].getCurrent()
		if cur:
			self.session.openWithCallback(self.deleteCB, MessageBox, _("Are you sure you want to remove your network mount ?"), type=MessageBox.TYPE_YESNO, default=False)

	def deleteCB(self, answer):
		if answer:
			self.doDelete()

	def doDelete(self, returnValue=None):
		cur = self["config"].getCurrent()
		if cur:
			returnValue = cur[1]
			print('returnValue', returnValue)
			self.applyConfigRef = self.session.openWithCallback(self.applyConfigfinishedCB, MessageBox, _("Please wait while removing your network mount..."), type=MessageBox.TYPE_INFO, enable_input=False)
			iAutoMount.removeMount(returnValue, self.removeDataAvail)

	def removeDataAvail(self, data):
		print('!!!!!!remove mount test1', data)
		if data:
			iAutoMount.writeMountsConfig()
			iAutoMount.getAutoMountPoints(self.deleteDataAvail)

	def deleteDataAvail(self, data):
		print('!!!!!!remove mount test2', data)
		if self.applyConfigRef.execing:
			self.applyConfigRef.close(data)

	def applyConfigfinishedCB(self, data):
		print('!!!!!!remove mount test3', data)
		if data:
			print('!!!!!! show removed popup')
			self.session.openWithCallback(self.ConfigfinishedCB, MessageBox, _("Your network mount has been removed."), type=MessageBox.TYPE_INFO, timeout=10)
		elif data is False:
			self.session.open(MessageBox, _("A network mount could not be restored."), type=MessageBox.TYPE_ERROR)

	def ConfigfinishedCB(self, data):
		print('!!!!!!remove mount test4', data)
		if data is not None:
			if data:
				print('finihed showlist')
				self.showMountsList()
