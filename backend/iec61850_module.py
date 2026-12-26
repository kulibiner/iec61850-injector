import sys
import re
from contextlib import contextmanager
import pyiec61850.pyiec61850 as iec61850
from pyiec61850.mms.utils import LinkedListGuard, safe_linked_list_to_list

HEALTHY_STATUS_MAP = {
    "Healthy",
    "Logical Ref Not Valid",
    "Directory Not Valid",
    "Unknown Data Type",
}

def _err(result) -> int:
    if isinstance(result, (tuple, list)):
        return result[-1]
    else:
        return result
    

class IEDViewer:
    def __init__(self):
        """
        Set host and port IED Target
        """

        self.host:str | None = None
        self.port:int | None = None
        self.logicalDevice: list[str] = []
        self.lnMatrix: dict[str, list[str]] = {}

    @contextmanager
    def _connect(self):
        """
        Connecting to IED

        Returns:
            Connection Object

        Raises:
            RuntimeError: When failed to connect with IED
        """

        host, port = self.host, self.port

        if not host and not port:
            raise RuntimeError("Host/Port cannot be blank.")

        con = iec61850.IedConnection_create()

        # Create object connection
        try:
            err = _err(iec61850.IedConnection_connect(con, host, port))

            if err != iec61850.IED_ERROR_OK:
                raise RuntimeError(f"Failed to connect with IED!{err}")

            yield con

        # Destroy
        finally:
            iec61850.IedConnection_close(con)
            iec61850.IedConnection_destroy(con)

    def init(self, host:str, port:int):
        """
        Initiate Communication with IED then discover all Logical Device and Logical Node

        Args:
            host: IP Address IED
            port: Port IED

        Raises:
            RuntimeError when failed to connect with IED
        """

        self.host, self.port = host, port

        print("Reading IED Directory...")

        with self._connect() as con:
            logicalDevice_list, err = iec61850.IedConnection_getLogicalDeviceList(con)

            if err != iec61850.IED_ERROR_OK:
                raise RuntimeError(f"Failed to connect with IED. {err}")


            # Discover all logical Device
            with LinkedListGuard(logicalDevice_list) as guard:
                self.logicalDevice = safe_linked_list_to_list(guard.list)

            # Discover all logical Node in every Logical Device
            for ld in self.logicalDevice:
                logicalNode_list, err = iec61850.IedConnection_getLogicalDeviceDirectory(con, ld)

                with LinkedListGuard(logicalNode_list) as guard:
                    self.lnMatrix[ld] = safe_linked_list_to_list(guard.list)

        print("All directory are discovered!")

    def getLogical(self):
        for i, ld in enumerate(self.logicalDevice):
            print(f"{i}. {ld}")

            for j, ln in enumerate(self.lnMatrix[ld]):
                print(f"    {i}.{j}  {ln}")


    def _private_read(self, con, ld:str, ln:str, data_object:str):
        """
        Read parameter from IED. FOR PRIVATE USE ONLY !
        """
        fullPathRef = f"{ld}/{ln}.{data_object}"
        parent_ref, name = fullPathRef.rsplit(".", 1) 

        # Getting data directory
        lst, err = iec61850.IedConnection_getDataDirectoryFC(con, parent_ref)

        print(f"{fullPathRef}")

        if err != iec61850.IED_ERROR_OK:
            raise RuntimeError(f"Failed to get data directory from IED. {err}")

        fc = None

        with LinkedListGuard(lst) as guard:
            for entry in guard:
                m = re.fullmatch(r"(.+)\[(\w+)\]", entry)
                if m and m.group(1) == name:
                    fc = getattr(iec61850, f"IEC61850_FC_{m.group(2)}")

        # exracting raw value from IED
        mms, err = iec61850.IedConnection_readObject(con, fullPathRef, fc)

        if err != iec61850.IED_ERROR_OK:
            raise RuntimeError(f"Failed to read parameter from IED. {err}")

        # Returning value with valid data type
        try:
            dataType = iec61850.MmsValue_getType(mms)

            if dataType == iec61850.MMS_BOOLEAN:
                return iec61850.MmsValue_getBoolean(mms)
            elif dataType == iec61850.MMS_FLOAT:
                return iec61850.MmsValue_toFloat(mms)
            elif dataType == iec61850.MMS_INTEGER:
                return iec61850.MmsValue_toInt64(mms)
            elif dataType == iec61850.MMS_UNSIGNED:
                return iec61850.MmsValue_toUint32(mms)
            elif dataType == iec61850.MMS_STRING:
                return iec61850.MmsValue_toString(mms)

            # Return None if MMS not valid
            return None
        
        finally:
            iec61850.MmsValue_delete(mms)

        

    def single_read(self, logical_ref:float | str, data_object:str):
        """
        Read single parameter from IED

        Args:
            logical_ref = Full ref. logical Device and Node OR Number from lnMatrix
            data_object = Full data object from IED
        """

        if isinstance(logical_ref, float):
            # Converting float to string
            logicalPath = str(logical_ref).split(".")

            ##### Numeric Mode Logical
            # # Converting member to int
            # for i in range(len(logicalPath)):
            #     logicalPath[i] = int(logicalPath[i])

            # if logicalPath[0] > len(self.logicalDevice) - 1:
            #     raise RuntimeError(f"Logical Device value exceeds the limit")

            # lnKeyName = self.logicalDevice[logicalPath[0]]

            # if logicalPath[1] > len(self.lnMatrix[lnKeyName]) - 1:
            #     raise RuntimeError(f"Logical Node value exceeds the limit")

            # Getting key name
            ld = self.logicalDevice[logicalPath[0]]
            ln = self.lnMatrix[ld][logicalPath[1]]
            
            with self._connect() as con:
                return self._private_read(con, ld, ln, data_object)

        elif isinstance(logical_ref, str):
            logicalPath = logical_ref.split("/")

            if len(logicalPath) != 2:
                status = 0

            with self._connect() as con:
                val = self._private_read(con, logicalPath[0], logicalPath[1], data_object)
                return val

###############################################################
if __name__ == "__main__":
    ied = IEDViewer()

    ied.init("127.0.0.1", 102)

    # ied.getLogical()
    
    val = ied.single_read("B1Q32FN4Measurements/PriFouMMXU1", "PPV.phsAB.cVal.mag.f")

    print(val)