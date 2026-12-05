"""
    .. module:: runpodgputype
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Module that contains the :class:`RunpodGpuType` model
                   describing a RunPod GPU type catalog entry (REST v2
                   ``GpuType``).

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


from typing import Any, Dict, List, Optional


class RunpodGpuType:
    """
        A RunPod GPU type catalog entry.

        Carries the provider GPU type identifier, a display name, the
        per-card memory in GiB, and whether the GPU type is offered on
        Secure Cloud and on Community Cloud (REST v2 ``secure`` /
        ``community``).

        ``secure_data_centers`` / ``community_data_centers`` are retained for
        callers written against REST v1, which listed data centers per cloud.
        REST v2 does not report per-cloud data-center lists, so records
        parsed from v2 leave them empty; :attr:`offers_secure_cloud` and
        :attr:`offers_community_cloud` answer the availability question for
        both shapes.
    """

    def __init__(self, *, gpu_type_id: str, display_name: str,
                 memory_gb: int,
                 secure_data_centers: Optional[List[str]] = None,
                 community_data_centers: Optional[List[str]] = None,
                 secure_cloud: Optional[bool] = None,
                 community_cloud: Optional[bool] = None) -> None:
        """
            Initialize a :class:`RunpodGpuType`.

            :param gpu_type_id: The RunPod GPU type identifier.
            :param display_name: A human-readable GPU name.
            :param memory_gb: The per-card memory in GiB.
            :param secure_data_centers: Deprecated (REST v1): data centers
                offering Secure Cloud capacity for the GPU type.
            :param community_data_centers: Deprecated (REST v1): data
                centers offering Community Cloud capacity for the GPU type.
            :param secure_cloud: Whether the GPU type is offered on Secure
                Cloud; ``None`` derives it from ``secure_data_centers``.
            :param community_cloud: Whether the GPU type is offered on
                Community Cloud; ``None`` derives it from
                ``community_data_centers``.

            :returns: ``None``.
        """
        self.gpu_type_id = gpu_type_id
        self.display_name = display_name
        self.memory_gb = memory_gb
        self.secure_data_centers: List[str] = []
        if secure_data_centers is not None:
            self.secure_data_centers = list(secure_data_centers)
        self.community_data_centers: List[str] = []
        if community_data_centers is not None:
            self.community_data_centers = list(community_data_centers)
        self.secure_cloud = secure_cloud
        self.community_cloud = community_cloud
        return

    @property
    def offers_secure_cloud(self) -> bool:
        """
            Whether the GPU type is offered on Secure Cloud.

            :returns: The ``secure`` flag, or (when it is unknown) whether any
                Secure Cloud data center is listed.
        """
        if self.secure_cloud is not None:
            rtnval = bool(self.secure_cloud)
            return rtnval

        rtnval = len(self.secure_data_centers) > 0
        return rtnval

    @property
    def offers_community_cloud(self) -> bool:
        """
            Whether the GPU type is offered on Community Cloud.

            :returns: The ``community`` flag, or (when it is unknown) whether
                any Community Cloud data center is listed.
        """
        if self.community_cloud is not None:
            rtnval = bool(self.community_cloud)
            return rtnval

        rtnval = len(self.community_data_centers) > 0
        return rtnval

    def to_dict(self) -> Dict[str, Any]:
        """
            Serialize this :class:`RunpodGpuType` to a REST v2 ``GpuType``
            payload.

            The emitted keys match the primary key names that
            :meth:`from_dict` reads, so ``from_dict(to_dict(x))``
            reconstructs an equal record (the v1 data-center lists are not
            part of the v2 shape and are not emitted).

            :returns: A dictionary payload describing this GPU type.
        """
        rtnval: Dict[str, Any] = {
            "id": self.gpu_type_id,
            "name": self.display_name,
            "memory": self.memory_gb,
            "secure": self.offers_secure_cloud,
            "community": self.offers_community_cloud,
        }
        return rtnval

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RunpodGpuType":
        """
            Build a :class:`RunpodGpuType` from a REST v2 ``GpuType`` payload.

            :param data: The raw GPU-type dictionary.

            :returns: A populated :class:`RunpodGpuType`.
        """
        gpu_type_id = data.get("id")
        if gpu_type_id is None:
            gpu_type_id = data.get("gpu_type_id", "")

        display_name = data.get("name")
        if display_name is None:
            display_name = data.get("display_name", "")

        memory_gb = data.get("memory")
        if memory_gb is None:
            memory_gb = data.get("memory_gb", 0)

        secure_cloud = data.get("secure")
        community_cloud = data.get("community")

        rtnval = cls(gpu_type_id=gpu_type_id, display_name=display_name,
                     memory_gb=memory_gb, secure_cloud=secure_cloud,
                     community_cloud=community_cloud)
        return rtnval


__all__ = ["RunpodGpuType"]
