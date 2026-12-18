# vim: ts=4 sw=4 tw=100 et ai si
#
# Copyright (C) 2019-2023 Intel Corporation
# SPDX-License-Identifier: BSD-3-Clause
#
# Author: Artem Bityutskiy <artem.bityutskiy@linux.intel.com>

"""
This module provides API for configuring the ETF (Earliest Tx time First) qdisc (queuing
discipline).
"""

import re
from pepclibs.helperlibs import Logging, ToolChecker, LocalProcessManager, ClassHelpers, ProcHelpers
from pepclibs.helperlibs import KernelModule, KernelVersion
from pepclibs.helperlibs.Exceptions import Error

_LOG = Logging.getLogger(f"{Logging.MAIN_LOGGER_NAME}.wult.{__name__}")

class ETFQdisc(ClassHelpers.SimpleCloseContext):
    """
    This module provides API for configuring the ETF (Earliest Tx time First) qdisc (queuing
    discipline).
    """

    def reset_root_qdisc(self):
        """Reset root qdisc to defaults."""

        # Reset the qdisc of the network interface to default. The command may fail, for example if
        # the configuration is already "default", so ignore the errors.
        self._pman.run(f"tc qdisc del dev {self._ifname} root", su=True)

    def configured(self):
        """Return 'True' if network ETF qdisc has been configured."""

        cmd = f"tc qdisc show dev {self._ifname}"
        stdout, _ = self._pman.run_verify(cmd)
        if not stdout or "qdisc etf " not in stdout:
            return False
        return True

    def _load_modules(self):
        """Load required kernel modules."""

        for modname in ("sch_etf", "sch_mqprio"):
            modobj = KernelModule.KernelModule(modname, self._pman)
            modobj.load()
            self._loaded_modules.append(modobj)

    def _run_tc_cmd(self, cmd):
        """This is a helper for running a 'tc' command specified in 'cmd'."""

        # The error check below matches English error messages, so force the C locale.
        stdout, stderr, exitcode = self._pman.run(cmd, env={"LC_ALL": "C"}, su=True)
        if exitcode:
            errmsg = self._pman.get_cmd_failure_msg(cmd, stdout, stderr, exitcode)
            errors = {"Operation not supported",
                      "Specified qdisc not found",
                      "Specified qdisc kind is unknown"}
            if any(err in stderr for err in errors):
                errmsg += "\n\n"
                pkgname = self._tchk.tool_to_pkg("sch_etf.ko")
                if pkgname:
                    kver = KernelVersion.get_kver(pman=self._pman)
                    errmsg += f"Try to install package '{pkgname}'{self._pman.hostmsg}\n"      \
                              f"Currently running kernel version is '{kver}', make sure the\n" \
                              f"installed '{pkgname}' also has version '{kver}'.\n"
                errmsg += "Try to ensure that the kernel has the following features enabled:\n"    \
                          "* QoS / fair queuing (CONFIG_NET_SCHED)\n"                              \
                          "* Multi-queue priority scheduler (CONFIG_NET_SCH_MQPRIO)\n"             \
                          "* Earliest TxTime First (CONFIG_NET_SCH_ETF)\n"                         \
                          "* Netfilter (CONFIG_NETFILTER_NETLINK)\n\n"                             \
                          "Make sure these kernel modules are available: 'sch_etf', 'sch_mqprio'." \
                          "Make sure you can load them, e.g., try 'modprobe sch_mqprio'."

            elif "Unknown qdisc \"etf\"" in stderr:
                errmsg += self._old_tc_err_msg

            raise Error(errmsg)

        return stdout, stderr, exitcode

    def start_phc2sys(self, sync_period=5, tai_offset=37):
        """
        Start the 'phc2sys' process in order to synchronize the host and NIC time. The arguments are
        as follows.
          * sync_period - how often to synchronize (every 5 seconds).
          * tai_offset - current TAI offset in seconds (TAI time - real time).
        """

        # Kill a possibly stale 'phc2sys' process.
        ProcHelpers.signal_processes(r"^phc2sys .*", include_children=True, log=True,
                                   name="stale 'phc2sys' processes", pman=self._pman, su=True)

        freq = 1.0 / sync_period
        cmd = f"{self._phc2sys_path} -s CLOCK_REALTIME -c {self._ifname} -R {freq:.5} -O " \
              f"{tai_offset}"
        self._phc2sys_proc = self._pman.run_async(cmd, su=True)

        # Make sure the process did not exit immediately.
        stdout, stderr, exitcode = self._phc2sys_proc.wait(timeout=1)
        if exitcode is not None:
            msg = self._phc2sys_proc.get_cmd_failure_msg(stdout, stderr, exitcode)
            raise Error(f"can't synchronize the NIC and system clocks, 'phc2sys' exited:\n{msg}")

    def stop_phc2sys(self):
        """ Stop the 'phc2sys' process."""

        _LOG.debug("killing the the phc2sys process PID %d%s",
                   self._phc2sys_proc.pid, self._pman.hostmsg)
        ProcHelpers.signal_pids((self._phc2sys_proc.pid,), include_children=True, must_die=False,
                              pman=self._pman, su=True)
        self._phc2sys_proc.close()
        self._phc2sys_proc = None

    def configure(self):
        """Configure the ETF qdisc."""

        _LOG.debug("setting up ETF qdisc with handover delta %d nanoseconds", self._handover_delta)

        stdout, _ = self._pman.run_verify(f"{self._tc_path} -V")
        match = re.match(r"^tc utility, iproute2-(ss)?(.*)$", stdout.strip())
        if not match:
            raise Error(f"failed to parse version number of the 'tc' tool{self._pman.hostmsg}")

        # 'tc' version numbering changed from date based (e.g. "tc utility, iproute2-ss180129") to
        # regular version numbering corresponding to kernel version (e.g. "tc utility,
        # iproute2-5.8.0") Any version with new style is new enough.
        if match.group(1) == "ss" and int(match.group(2)) < 181023:
            raise Error(self._old_tc_err_msg)

        self.reset_root_qdisc()

        cmd = f"{self._tc_path} qdisc replace dev {self._ifname} parent root handle 100 mqprio " \
              f"num_tc 3 map 2 2 1 0 2 2 2 2 2 2 2 2 2 2 2 2 queues 1@0 1@1 2@2 hw 0"
        self._run_tc_cmd(cmd)

        cmd = f"{self._tc_path} qdisc add dev {self._ifname} parent 100:1 etf offload clockid " \
              f"CLOCK_TAI delta {self._handover_delta}"
        self._run_tc_cmd(cmd)

        # Here is the behavior we observed in kernel version 4.19: resetting the qdisc resets the
        # NIC, and the carrier disappears for some time. Let's wait for it to appear.
        _LOG.debug("waiting for carrier on network interface '%s'%s", self._ifname,
                   self._pman.hostmsg)
        self._netif.wait_for_carrier(10)

    def __init__(self, netif, tc_path="tc", handover_delta=500000, phc2sys_path="phc2sys",
                 pman=None):
        """
        Class constructor. The arguments are as follows.
          * netif - the 'NetIface' object of network device used for measurements.
          * tc_path - path to the 'tc' tool that should be used for setting up the ETF qdisc.
          * handover_delta - the qdisc delta - the time offset in microseconds when the qdisc hands
                             the packet over to the network driver.
          * phc2sys_path - path to the 'phc2sys' tool that will be run in background and
                           periodically synchronize the host and NIC clock.
          * pman - the process manager object that defines the host to configure the ETF qdisc on
                   (default is the local host).

        Note about phc2sys.

        When ETF qdisc offloads packets to the NIC, it is important to keep host and NIC times in
        sync, because Linux kernel API accept absolute time values to send the packets at, and these
        values are passed down to the NIC as-is. If NIC's time is different, the packets will be
        sent at incorrect time or just dropped causing errors like "missing deadline".
        """

        self._pman = pman
        self._netif = netif
        self._ifname = netif.ifname

        self._close_pman = pman is None

        self._tchk = None
        self._tc_path = None

        self._phc2sys_path = None
        self._phc2sys_proc = None

        self._handover_delta = None
        self._old_tc_err_msg = None

        self._loaded_modules = []

        if not self._pman:
            self._pman = LocalProcessManager.LocalProcessManager()

        self._handover_delta = int(handover_delta * 1000)

        self._tchk = ToolChecker.ToolChecker(self._pman)

        self._tc_path = self._tchk.check_tool(tc_path)
        self._phc2sys_path = self._tchk.check_tool(phc2sys_path)

        self._old_tc_err_msg = f"the 'tc' tool installed{self._pman.hostmsg} is not new enough " \
                               f"and does not support the ETF qdisc.\nPlease, install 'tc' " \
                               f"version '181023' or greater.\nThe 'tc' tool is part of the " \
                               f"'iproute2' project. Run 'tc -V' to check its version."

        self._load_modules()

    def close(self):
        """Stop the measurements."""

        if getattr(self, "_phc2sys_proc", None):
            self.stop_phc2sys()
            self._phc2sys_proc = None

        for modobj in self._loaded_modules:
            modobj.close()

        ClassHelpers.close(self, close_attrs={"_tchk": True, "_pman": self._close_pman})
