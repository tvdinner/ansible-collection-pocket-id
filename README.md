# tvdinner.pocket_id

Manage Pocket ID OIDC clients, users, groups and custom claims. Part of the [tvdinner](https://gitea.stump.rocks/tvdinner)
collection family; HTTP handling comes from `tvdinner.core`'s shared REST
client.

## Install

```sh
ansible-galaxy collection install git+https://gitea.stump.rocks/tvdinner/ansible-collection-pocket-id.git
```

Requires `tvdinner.core`.

## Development

```sh
git clone https://gitea.stump.rocks/tvdinner/ansible-collection-core.git ../tvdinner-core
make check   # lint + test
```

## License

MIT
