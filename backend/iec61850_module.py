import sys
from contextlib import contextmanager
import pyiec61850.pyiec61850 as iec61850
from pyiec61850.mms.utils import LinkedListGuard, safe_linked_list_to_list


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

        print("Reading IED Parameter...")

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

    def getLogical(self):
        for i, ld in enumerate(self.logicalDevice):
            print(f"{i}.  {ld}")

            for j, ln in enumerate(self.lnMatrix[ld]):
                print(f"  {i}.{j}  {ln}")


    def _private_read(self, con, ld:str, ln:str, data_object:str):
        """
        Read parameter from IED. FOR PRIVATE USE ONLY !
        """
        fullPathRef = f"{ld}/{ln}.{data_object}"
        name = data_object.rsplit(".", 1)

        

    def single_read(self, logical_ref:float | str, data_object:str):
        """
        Read single parameter from IED

        Args:
            logical_ref = Full ref. logical Device and Node OR Number from lnMatrix
            data_object = Full data object from IED
        """

        # Numeric mode logical Path
        if isinstance(logical_ref, float):
            # LogicalPath [0] = Logical Device, LogicalPath[1] = Logical Node
            logicalPath = logical_ref.split(".")

            # Length validation
            if len(logicalPath) != 2:
                raise RuntimeError(f"Numeric logical path is not valid!. length: {len(logicalPath)}")

            # Logical Device length validation
            if logicalPath[0] > len(self.logicalDevice) - 1:
                raise RuntimeError(f"Logical Device exceed actual value")

            # Logical Node length validation
            if logicalPath[1] > len(self.lnMatrix[logicalPath[0]]) - 1:
                raise RuntimeError("Logical Node exceed actual value")

            self._private_read(logicalPath[0], logicalPath[1], data_object)

        # String mode logical Path
        elif isinstance(logical_ref, str):
            logicalPath = logical_ref.split("/")

            # Length Validation
            if len(logicalPath) != 2:
                raise RuntimeError(f"String Logical path not valid")

            self._private_read(logicalPath[0], logicalPath[1], data_object)

            

###############################################################
if __name__ == "__main__":
    ied = IEDViewer()

    ied.init("127.0.2123.1", 102)

    ied.getLogical()