# Deployment

A new subdomain should be enabled for this functionality. We propose `search.canonical.com`: 

* `search.canonical.com` \- Can be a “global search” page controlled by the web team.  
* `search.canonical.com/v1/publish/` \- for the API endpoints for the publication API.  
* `search.canonical.com/v1/search/ -` for the API endpoints for the consumption API.

`search.canonical.com` will route to the web content cache, and additional records for the sub-paths can be routed to the publication and consumption APIs deployed on PS7.

Ingress on the PS7 k8s instance will split the connection to the different APIs.

```
juju deploy ingress-configurator consumption --config hostname=search.canonical.com --config paths=/v1/search

juju deploy ingress-configurator publication --config hostname=search.canonical.com --config paths=/v1/publication/
```

