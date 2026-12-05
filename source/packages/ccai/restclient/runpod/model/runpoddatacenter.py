"""
    .. module:: runpoddatacenter
        :platform: Darwin, Linux, Unix, Windows
        :synopsis: Module that contains the :class:`RunpodDataCenter` model
                   describing a RunPod data-center catalog entry (REST v2
                   ``DataCenter``).

    .. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2026, Code Craft AI LLC"
__credits__ = []


from typing import Any, Dict, List, Optional


class RunpodDataCenter:
    """
        A RunPod data-center catalog entry.

        Carries the provider data-center identifier, a human-readable name,
        the region, whether the data center supports global networking, the
        network-volume tiers it supports, and its compliance certifications.

        ``secure_cloud`` is retained for callers written against REST v1.
        REST v2 does not report it, so records parsed from v2 carry ``None``.
    """

    def __init__(self, *, data_center_id: str, name: str,
                 secure_cloud: Optional[bool] = None,
                 region: Optional[str] = None,
                 global_network: bool = False,
                 network_volume_types: Optional[List[str]] = None,
                 compliance: Optional[List[str]] = None) -> None:
        """
            Initialize a :class:`RunpodDataCenter`.

            :param data_center_id: The RunPod data-center identifier.
            :param name: The data-center name.
            :param secure_cloud: Deprecated (REST v1): whether the data
                center is part of Secure Cloud; ``None`` when unknown.
            :param region: The data-center region (for example
                ``NORTH_AMERICA``).
            :param global_network: Whether global networking is supported.
            :param network_volume_types: The supported network-volume tiers.
            :param compliance: The compliance certifications held.

            :returns: ``None``.
        """
        self.data_center_id = data_center_id
        self.name = name
        self.secure_cloud = secure_cloud
        self.region = region
        self.global_network = global_network
        self.network_volume_types: List[str] = []
        if network_volume_types is not None:
            self.network_volume_types = list(network_volume_types)
        self.compliance: List[str] = []
        if compliance is not None:
            self.compliance = list(compliance)
        return

    def to_dict(self) -> Dict[str, Any]:
        """
            Serialize this :class:`RunpodDataCenter` to a REST v2
            ``DataCenter`` payload.

            The emitted keys match the primary key names that
            :meth:`from_dict` reads, so ``from_dict(to_dict(x))``
            reconstructs an equal record.  ``secureCloud`` (not a v2 field)
            is emitted only when it is known.

            :returns: A dictionary payload describing this data center.
        """
        rtnval: Dict[str, Any] = {
            "id": self.data_center_id,
            "name": self.name,
            "region": self.region,
            "globalNetwork": self.global_network,
            "networkVolumeTypes": list(self.network_volume_types),
            "compliance": list(self.compliance),
        }
        if self.secure_cloud is not None:
            rtnval["secureCloud"] = self.secure_cloud
        return rtnval

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RunpodDataCenter":
        """
            Build a :class:`RunpodDataCenter` from a REST v2 ``DataCenter``
            payload.

            :param data: The raw data-center dictionary.

            :returns: A populated :class:`RunpodDataCenter`.
        """
        data_center_id = data.get("id")
        if data_center_id is None:
            data_center_id = data.get("data_center_id", "")

        name = data.get("name", "")

        secure_cloud = data.get("secureCloud")
        if secure_cloud is not None:
            secure_cloud = bool(secure_cloud)

        region = data.get("region")
        global_network = bool(data.get("globalNetwork", False))
        network_volume_types = data.get("networkVolumeTypes")
        compliance = data.get("compliance")

        rtnval = cls(data_center_id=data_center_id, name=name,
                     secure_cloud=secure_cloud, region=region,
                     global_network=global_network,
                     network_volume_types=network_volume_types,
                     compliance=compliance)
        return rtnval


__all__ = ["RunpodDataCenter"]
